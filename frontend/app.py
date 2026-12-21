import os
import requests
import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

load_dotenv()
API = os.getenv('COMPLAINT_API_URL', 'http://localhost:8002').rstrip('/')
STATES = ['Open','In Progress','Waiting For Approval','Resolved','Escalated']
COLORS = dict(zip(STATES,['#0A277C','#0B8FE5','#B45309','#0F766E','#9F1239']))
CATEGORIES = ['unknown','billing','account','network_connectivity','service_activation','roaming','previous_complaint','other']
PRIORITIES = ['LOW','MEDIUM','HIGH','URGENT']
st.set_page_config(page_title='Telecom Care', page_icon=':material/support_agent:', layout='wide')
st.markdown('''<style>.block-container{padding-top:2rem;padding-bottom:2rem;max-width:1500px} [data-testid="stMetric"]{min-height:100px} h1{font-size:2rem} h2{font-size:1.35rem;color:#0A277C} [data-testid="stSidebar"] h1{color:#FFFFFF} [data-testid="stSidebar"] [data-testid="stCaptionContainer"]{color:#EAF2FF} [data-testid="stMetric"]{background:#FFFFFF;border-radius:10px}</style>''',unsafe_allow_html=True)

def api(method,path,**kwargs):
    r=requests.request(method,API+path,timeout=(5,150),**kwargs)
    r.raise_for_status()
    return r.json()

def error(exc):
    if isinstance(exc,requests.Timeout): msg='Request timed out. Refresh the ticket before retrying; the operation may have completed.'
    elif isinstance(exc,requests.ConnectionError): msg=f'Complaint API unavailable at {API}. Check Uvicorn and the configured port.'
    elif isinstance(exc,requests.HTTPError):
        r=exc.response
        try: detail=r.json().get('detail','')
        except ValueError: detail='No structured error returned.'
        msg=f'API returned HTTP {r.status_code}: {detail}'
    else: msg=f'Unexpected application error ({type(exc).__name__}). Check the terminal logs.'
    st.error(msg)

def pretty(v): return 'Not classified' if v in (None,'','unknown') else str(v).replace('_',' ').title()
def flash(message,kind='success'):
    st.session_state.notice=(message,kind)
def navigate(page,cid=None):
    st.session_state.page=page
    if page == 'Complaints':
        st.session_state.queue_visit=st.session_state.get('queue_visit',0)+1
    if cid: st.session_state.selected=cid
    st.rerun()
def show_value(value):
    if isinstance(value,list):
        if value and all(isinstance(x,dict) for x in value):
            try: st.dataframe(pd.json_normalize(value),width='stretch',hide_index=True)
            except Exception: st.json(value)
        else:
            for x in value: show_value(x)
    elif isinstance(value,dict):
        for k,v in value.items():
            st.caption(pretty(k)); show_value(v)
    elif value is not None: st.text(str(value))
def field(label,value):
    if value not in (None,'',[],{}):
        st.markdown('**'+label+'**'); show_value(value)

def run(cid):
    try:
        with st.status('Investigating complaint…',expanded=True) as progress:
            st.write('Running classification and evidence checks. Billing requests may call the external Billing Agent.')
            api('POST',f'/complaints/{cid}/investigate')
            progress.update(label='Investigation completed',state='complete')
        flash('Investigation completed. Review the evidence before submitting a decision.')
        navigate('Ticket',cid)
    except Exception as exc: error(exc)

if 'page' not in st.session_state: st.session_state.page='Dashboard'
with st.sidebar:
    st.title('Telecom Care')
    st.caption('CUSTOMER OPERATIONS')
    for label,icon in [('Dashboard',':material/dashboard:'),('Complaints',':material/list_alt:'),('Create complaint',':material/add_circle:')]:
        if st.button(label,icon=icon,width='stretch',type='primary' if st.session_state.page==label else 'secondary'): navigate(label)
    st.divider()
    csr=st.text_input('Assigned CSR',value=os.getenv('DEFAULT_CSR_ID','CSR-001')).strip()
    try:
        health=requests.get(API+'/health',timeout=3); health.raise_for_status()
        if health.json().get('service')!='csr-complaints': st.warning('Unexpected backend service')
        else: st.caption('● Complaint API online')
    except Exception: st.caption('○ Complaint API unavailable')
    st.caption('Investigations require manual initiation and CSR approval.')
page=st.session_state.page
if 'notice' in st.session_state:
    msg,kind=st.session_state.pop('notice'); getattr(st,kind)(msg); st.toast(msg)
try:
    if page=='Dashboard':
        st.title('Operations overview'); st.caption('Complaint volumes and resolution status · all CSRs')
        d=api('GET','/dashboard'); counts=d.get('statuses',{})
        for col,(label,value) in zip(st.columns(6),[('Total',d.get('total',0))]+[(s,counts.get(s,0)) for s in STATES]): col.metric(label,value,border=True)
        a,b=st.columns([1,1.5])
        frame=pd.DataFrame({'Status':STATES,'Tickets':[counts.get(s,0) for s in STATES]})
        with a:
            with st.container(border=True):
                st.subheader('Status distribution')
                fig=px.pie(frame,names='Status',values='Tickets',hole=.65,color='Status',color_discrete_map=COLORS)
                fig.update_layout(height=280,margin=dict(l=5,r=5,t=5,b=5),legend=dict(orientation='h',y=-.1)); st.plotly_chart(fig,width='stretch',config={'displayModeBar':False})
        with b:
            with st.container(border=True):
                st.subheader('Tickets by category')
                rows=[{'Category':pretty(k),'Status':s,'Tickets':v.get(s,0)} for k,v in d.get('by_category',{}).items() for s in STATES]
                if rows:
                    fig=px.bar(pd.DataFrame(rows),y='Category',x='Tickets',color='Status',color_discrete_map=COLORS,orientation='h')
                    fig.update_layout(height=280,margin=dict(l=5,r=5,t=5,b=5),legend=dict(orientation='h',y=-.2),yaxis_title=''); st.plotly_chart(fig,width='stretch',config={'displayModeBar':False})
                else: st.info('No category data yet.')
        if st.button('Open complaint queue',type='primary'): navigate('Complaints')
    elif page=='Create complaint':
        st.title('Create complaint'); st.caption('Register the customer concern. AI investigation is started separately.')
        with st.form('create',clear_on_submit=False,border=True):
            a,b=st.columns(2); cid=a.text_input('Customer ID *',placeholder='C1003'); name=b.text_input('Customer name *'); contact=a.text_input('Contact number *'); priority=b.selectbox('Priority',PRIORITIES); text=st.text_area('Complaint description *',height=140)
            st.caption('Use the actual Billing Agent customer ID for billing investigations; do not guess a mapping.')
            submitted=st.form_submit_button('Create complaint',type='primary',width='stretch')
        if submitted:
            if not all(x.strip() for x in [cid,name,contact,text,csr]): st.warning('Complete all required fields, including assigned CSR.')
            else:
                with st.spinner('Creating complaint…'):
                    result=api('POST','/complaints',json=dict(customer_id=cid.strip().upper(),customer_name=name.strip(),contact_number=contact.strip(),priority=priority,complaint=text.strip(),assigned_csr=csr))
                flash(f"Complaint {result['complaint_id']} created successfully."); navigate('Ticket',result['complaint_id'])
    elif page=='Complaints':
        st.title('Complaint queue'); st.caption('Select one complaint to open its details.')
        a,b,c,d=st.columns([1,1,1,2]); cat=a.selectbox('Category',['All']+CATEGORIES,format_func=pretty); pri=b.selectbox('Priority',['All']+PRIORITIES); status=c.selectbox('Status',['All']+STATES); q=d.text_input('Search',placeholder='ID, customer or description')
        rows=api('GET','/complaints',params=dict(assigned_csr=csr,category=cat,priority=pri,status=status,q=q))
        st.caption(f'{len(rows)} matching complaints · CSR {csr}')
        if not rows: st.info('No matching complaints. Check the assigned CSR and clear filters.')
        else:
            frame=pd.DataFrame([{'Complaint ID':r['complaint_id'],'Customer':r['customer_name'],'Customer ID':r['customer_id'],'Category':pretty(r.get('category')),'Priority':r['priority'],'Status':r['status'],'Description':r['complaint']} for r in rows])
            import hashlib
            tablekey='queue_'+str(st.session_state.get('queue_visit',0))+'_'+hashlib.sha256(frame.to_json().encode()).hexdigest()[:16]
            event=st.dataframe(frame,width='stretch',height=440,hide_index=True,on_select='rerun',selection_mode='single-row',key=tablekey,column_config={'Description':st.column_config.TextColumn(width='large')})
            selection=event.selection.rows
            if len(selection)==1 and 0 <= selection[0] < len(rows):
                navigate('Ticket',rows[selection[0]]['complaint_id'])
    else:
        cid=st.session_state.selected; item=api('GET',f'/complaints/{cid}'); inv=item.get('investigation') or {}
        if st.button('Back to complaints',icon=':material/arrow_back:'): navigate('Complaints')
        st.title(cid); st.caption(f"{item['customer_name']} · {item['customer_id']} · {item.get('contact_number','')}")
        for col,(label,value) in zip(st.columns(4),[('Status',item['status']),('Priority',item['priority']),('Category',pretty(item.get('category'))),('Linked complaints',len(item.get('linked_complaints') or []))]): col.metric(label,value,border=True)
        with st.container(border=True): field('Customer complaint',item['complaint'])
        if item['status'] in ['Open','In Progress']:
            if st.button('Run Agent',type='primary',icon=':material/play_arrow:'): run(cid)
        if not inv: st.info('No investigation yet. Run the agent when ready.')
        else:
            overview,evidence,history=st.tabs(['Investigation','Evidence & trace','History'])
            with overview:
                billing=inv.get('billing_investigation')
                if billing:
                    st.subheader('Billing Agent result'); data=billing.get('data',{})
                    for k,v in data.items(): field(pretty(k),v)
                    with st.expander('Original Billing Agent response'): st.json(billing)
                else:
                    for label,key in [('Issue type','issue_type'),('Likely cause','likely_cause'),('Summary','summary'),('Findings','findings')]: field(label,inv.get(key))
                field('Clarification required',inv.get('clarification_question')); field('Recommended action',inv.get('recommended_action')); field('Suggested customer response',inv.get('sample_customer_response'))
            with evidence:
                field('Evidence',inv.get('evidence')); field('Workflow trace',inv.get('workflow_trace'))
            with history:
                for linked in item.get('linked_complaints') or []:
                    if linked!=cid and st.button(str(linked),key=f'linked_{linked}'): navigate('Ticket',linked)
                field('Comments',item.get('comments'))
            if item['status']=='Waiting For Approval':
                st.subheader('CSR decision'); st.caption('Review evidence before approving an action.')
                with st.form('decision_'+cid):
                    decision=st.radio('Action',['resolve','in_progress','escalate'],format_func=lambda x:{'resolve':'Resolve','in_progress':'In progress','escalate':'Escalate to Jira'}[x],horizontal=True)
                    response=st.text_area('Customer response',value=inv.get('sample_customer_response') or ''); comment=st.text_area('Internal note'); submit=st.form_submit_button('Submit decision',type='primary')
                if submit:
                    if decision=='resolve' and not response.strip(): st.warning('Enter a customer response before resolving.')
                    else:
                        with st.spinner('Applying CSR decision…'): result=api('POST',f'/complaints/{cid}/csr-action',json=dict(decision=decision,comment=comment,customer_response=response))
                        ticket=result.get('ticket') or {}; dry=ticket.get('mode')=='dry_run'; flash('Jira dry-run: no external issue created.' if dry else f"Complaint updated to {result.get('status')}",'warning' if dry else 'success'); st.rerun()
            field('Submitted CSR action',item.get('csr_decision')); field('CSR note',item.get('csr_comment')); field('Recorded customer response',item.get('customer_response')); field('Jira ticket',item.get('jira_ticket'))
        if not inv: field('Comments',item.get('comments'))
except Exception as exc: error(exc)
