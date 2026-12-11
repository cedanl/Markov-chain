from pathlib import Path
import pandas as pd
import numpy as np
import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
from io import BytesIO
from data_preparation import prepare_student_data
from markov_preparation import prepare_markov_data
ROOT=Path(__file__).resolve().parent
MODELS={'regressie':'Lineaire regressie','exponential_smoothing':'Exponential smoothing','stationair':'Stationair','gewogen_stationair':'Gewogen gemiddelde','laatste_jaar':'Laatste jaar','moving_average':'Moving average (3)'}
from hierarchisch_model import VARIANTEN, prepare_hierarchy, fit_predict, compare_actual, states, EXIT
LABELS={"M1":"M1 – Instelling", "M2":"M2 – Niveau × jaar", "M3":"M3 – College × jaar", "M4":"M4 – College × niveau × jaar"}
@st.cache_data
def load(csv,xlsx,mtime1,mtime2):
    return prepare_hierarchy(prepare_markov_data(prepare_student_data(pd.read_csv(csv,low_memory=False),pd.read_excel(xlsx))))
def setup(title):
    st.set_page_config(page_title=title,layout='wide',page_icon='🎓')
    try:
        a,b=ROOT/'Dataset28052026.csv',ROOT/'crebokoppeltabel.xlsx'
        df=load(str(a),str(b),a.stat().st_mtime_ns,b.stat().st_mtime_ns)
        years=sorted(map(int,df.studiejaar.unique()))
        if len(years)<6 or years!=list(range(years[0],years[-1]+1)): raise ValueError('Minimaal zes opeenvolgende studiejaren vereist.')
    except Exception as e:
        st.error(str(e)); st.stop()
    st.sidebar.header('Modelinstellingen')
    for key in ['variant','train_start','train_end','method','horizon','corona_pct']:
        if key in st.session_state: st.session_state[key]=st.session_state[key]
    variant=st.sidebar.selectbox('Statusindeling',list(VARIANTEN),index=3,format_func=LABELS.get,key='variant')
    # Minimaal drie trainingsjaren en één testjaar.
    start = st.sidebar.selectbox('Startjaar training', years[:-3], key='train_start')
    eindopties = [y for y in years[:-1] if y >= start + 2]
    standaard = min(max(years[-4], eindopties[0]), eindopties[-1])
    if st.session_state.get('train_end') not in eindopties:
        st.session_state['train_end'] = standaard
    eind = st.sidebar.selectbox('Eindjaar training', eindopties, key='train_end')
    train = [y for y in years if start <= y <= eind]
    test = [y for y in years if y > eind]
    model=st.sidebar.selectbox('Model',list(MODELS),format_func=MODELS.get,key="method")
    horizon=st.sidebar.slider('Prognosehorizon',1,5,1,key='horizon')
    pct=st.sidebar.slider('Coronacorrectie (%)',0,5,0,key='corona_pct')
    st.sidebar.caption(f'2020 → 2021: {100+pct}% | 2021 → 2022: {100-pct}%')
    st.sidebar.caption(f'Training {start}–{eind} | Test {test[0]}–{test[-1]}')
    st.sidebar.caption(f'{len(train)-1} overgangsmatrices voor validatie. Definitieve prognose gebruikt alle jaren.')
    if len(train) < 4:
        st.sidebar.warning('Slechts twee historische overgangen: trendmodellen zijn beperkt betrouwbaar.')
    return df,years,train,test,model,horizon,variant

def history(df,years):
    h=df.groupby('studiejaar').agg(Instroom=('instroom','sum'),Doorstroom=('doorstroom','sum'),Totaal=('student_id','size')).reindex(years,fill_value=0)
    h['Uitstroom']=df.groupby('studiejaar').uitstroom.sum().rename(index=lambda y:y+1).reindex(years,fill_value=0)
    h.loc[years[0],'Uitstroom']=np.nan
    return h.rename_axis('Studiejaar').reset_index()

@st.cache_data(show_spinner='Markov-model berekenen...')
def run(df,variant,train,targets,model,validation=False,corona=0):
    return fit_predict(df,variant,train,targets,model,validation,corona)

def calculate(df,variant,train,targets,model,validation=False):
    try: return run(df,variant,train,targets,model,validation,st.session_state.corona_pct)
    except ValueError as exc:
        st.error(str(exc)); st.stop()

def forecast_table(f,e,group=None):
    keys=['Studiejaar']+(group or [])
    return f.groupby(keys)[['Totaal','Instroom','Doorstroom']].sum().join(e.groupby(keys).Uitstroom.sum(),how='outer').fillna(0).reset_index()

def groups(variant):
    g={'Instelling':[]}
    for c in ['college','niveau']:
        if c in VARIANTEN[variant]: g[c.capitalize()]=[c]
    if {'college','niveau'}.issubset(VARIANTEN[variant]): g['College × niveau']=['college','niveau']
    return g

def validation(df,variant,train,test,group,all_variants=False):
    rows=[]
    for v in (VARIANTEN if all_variants else [variant]):
        if not set(group).issubset(VARIANTEN[v]): continue
        for m in MODELS:
            try:
                f,e,_,r=run(df,v,train,test,m,True,st.session_state.corona_pct)
                parts=[compare_actual(df,f,e,test,group)]
                d=pd.concat(parts,ignore_index=True); d['Model']=v+' / '+MODELS[m]; rows.append(d)
            except ValueError as exc: st.warning(f'{v} / {MODELS[m]}: {exc}')
    if not rows: st.stop()
    return pd.concat(rows,ignore_index=True)

def metrics(d, keys):
    rows = []
    for k, g in d.groupby(keys):
        e = g.Verschil
        k = k if isinstance(k, tuple) else (k,)
        werkelijk = g.Werkelijk.sum()
        voorspeld = g.Voorspeld.sum()
        mse = (e ** 2).mean()
        rows.append(dict(zip(keys, k)) | {
            'Werkelijk': werkelijk, 'Voorspeld': voorspeld,
            'Verschil': e.sum(), 'Absoluut totaalverschil': abs(e.sum()),
            'Verschil %': 100 * e.sum() / werkelijk if werkelijk else np.nan,
            'Som absolute fouten': e.abs().sum(),
            'MAE': e.abs().mean(), 'MSE': mse, 'RMSE': np.sqrt(mse),
            'MAPE': g['Fout %'].abs().mean(),
            'WAPE': 100 * e.abs().sum() / werkelijk if werkelijk else np.nan,
        })
    return pd.DataFrame(rows)

def chart(h, f, col):
    # Maximaal zes historische studiejaren; alle prognosejaren behouden.
    jaren = sorted(h['Studiejaar'].dropna().unique())[-6:]
    h = h.loc[h['Studiejaar'].isin(jaren)].sort_values('Studiejaar').copy()
    f = f.sort_values('Studiejaar').copy()
    fig = go.Figure()
    fig.add_scatter(x=h.Studiejaar, y=h[col], name='Werkelijk', mode='lines+markers')
    z = pd.concat([h.tail(1), f])
    fig.add_scatter(x=z.Studiejaar, y=z[col], name='Prognose', mode='lines+markers', line={'dash': 'dash'})
    fig.update_layout(yaxis_title='Studenten', xaxis_title='Studiejaar')
    fig.update_xaxes(dtick=1)
    st.plotly_chart(fig, use_container_width=True)

def download(tables,name):
    b=BytesIO()
    with pd.ExcelWriter(b,engine='openpyxl') as w:
        for k,v in tables.items(): v.to_excel(w,sheet_name=k[:31],index=False)
    st.download_button('Download Excel',b.getvalue(),name+'.xlsx')
def notice(repairs):
    if repairs: st.warning(f'{len(repairs)} model-statusrijen zonder bruikbare kansen kregen een behoudstatus als fallback. Zie Modeluitleg.')
