"""Build the submission report, including the 1-page CFO memo and SQL answer table."""
from pathlib import Path
import json,re,textwrap,html
import pandas as pd
import numpy as np
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak,Preformatted,Image,KeepTogether
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

B=Path(__file__).resolve().parent;O=B/'outputs'
A=json.loads((O/'answers.json').read_text());au=json.loads((O/'audit.json').read_text())
eff=pd.read_csv(O/'experiment_effects.csv');wk=pd.read_csv(O/'experiment_weekly.csv')
e=pd.read_csv(O/'unit_economics.csv');st=pd.read_csv(O/'store_decision.csv')
navy=colors.HexColor('#13213A');teal=colors.HexColor('#087D73');purple=colors.HexColor('#6B4BB6');gray=colors.HexColor('#4E5D72');light=colors.HexColor('#F2F5FA')
styles=getSampleStyleSheet()
styles.add(ParagraphStyle(name='TitleX',fontName='Helvetica-Bold',fontSize=24,leading=28,textColor=navy,spaceAfter=11))
styles.add(ParagraphStyle(name='SectionX',fontName='Helvetica-Bold',fontSize=13,leading=17,textColor=teal,spaceBefore=12,spaceAfter=6))
styles.add(ParagraphStyle(name='BodyX',fontName='Helvetica',fontSize=10,leading=14,textColor=navy,spaceAfter=7))
styles.add(ParagraphStyle(name='SmallX',fontName='Helvetica',fontSize=8.8,leading=11.6,textColor=gray,spaceAfter=5))
styles.add(ParagraphStyle(name='CellX',fontName='Helvetica',fontSize=8.6,leading=11,textColor=navy))
styles.add(ParagraphStyle(name='HeadX',fontName='Helvetica-Bold',fontSize=8.5,leading=11,textColor=colors.white))
styles.add(ParagraphStyle(name='CodeX',fontName='Courier',fontSize=9,leading=11.2,textColor=navy))
story=[]
def p(s,style='BodyX'):return Paragraph(s,styles[style])
def title(label,sub):
    story.extend([p(label,'TitleX'),p(sub,'SmallX'),Spacer(1,4)])
def body(s):story.append(p(s))
def small(s):story.append(p(s,'SmallX'))
def section(s):story.append(p(s,'SectionX'))
def page():story.append(PageBreak())
def table(headers,rows,widths,code_col=None):
    data=[[p(str(h),'HeadX') for h in headers]]
    for row in rows:
        data.append([v if isinstance(v,(Preformatted,Paragraph)) else p(html.escape(str(v)),'CellX') for v in row])
    t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),navy),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,light]),
       ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),
       ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),.7,teal)]))
    story.append(t);story.append(Spacer(1,7))
def num(x,d=2):return f'{x:,.{d}f}'
def chart_week():
    fig,ax=plt.subplots(figsize=(8.8,2.7))
    ax.axhline(0,color='#8291A7',ls='--',lw=1)
    ax.plot(wk.week,wk.difference,'o-',color='#6B4BB6',lw=2.5)
    ax.fill_between(wk.week,wk.ci_low,wk.ci_high,color='#C9B8F0',alpha=.55)
    ax.set_xticks(wk.week);ax.set_ylabel('Extra orders / assigned user');ax.set_xlabel('Study week')
    ax.spines[['top','right']].set_visible(False);ax.grid(axis='y',alpha=.2)
    fig.tight_layout();path=O/'weekly_effect.png';fig.savefig(path,dpi=150);plt.close(fig)
    return Image(str(path),width=500,height=153)
# 1 Memo
title('ZIPPTO / NIGHTSHIFT', 'CFO decision memo  |  26 December 2026  |  16 weeks of delivered-order data')
section('Keep selective coverage and phase out the blanket waiver')
body('<b>Do not expand midnight delivery as currently staffed.</b> Keep high-potential stores in Bengaluru/Mumbai in an optimization pilot; redesign shifts and coverage in Gurugram/Hyderabad. Test a paid or targeted-fee model, not an across-the-board shutdown.')
table(['Evidence','Decision implication'],[
 ['1. Night economics','29,343 orders; INR -21.52 contribution/order vs +97.17 day. Night losses INR 6.32 lakh (refund-adjusted INR 7.15 lakh).'],
 ['2. The initial lift fades','85.72% of night buyers repeat. Waiver increases night orders/user by 14.85% (p < 0.001); night conversion difference only +0.35 pp (95% CI -0.43 to +1.14 pp). Week 16 frequency lift is practically zero.'],
 ['3. Free delivery cuts night contribution','Night variable CM/user falls INR 12.48 (95% CI -14.16 to -10.80); day frequency shows no clear uplift. Total variable CM/user falls INR 7.47 (nominal p=.020, Holm p=.142).']
 ],[140,371])
section('What paid delivery alone could achieve')
body('Applying the control group’s contribution per user to all 42,000 users leaves an estimated INR 3.68 lakh loss over eight weeks. Closing that gap requires another INR 411 per store-night on average. Test whether staffing changes can deliver it without slowing service.')
section('Action plan | next 4 weeks')
body('<b>Retain:</b> SBEN01 is barely positive at INR +0.25/order before refunds (not a sustainable margin). Other Bengaluru stores need only about 2-3 more orders/night at their current variable contribution. Pilot staffing and fee schedules rather than scaling indiscriminately.')
body('<b>Reconfigure:</b> test consolidated catchments for the weakest night stores; compare variable contribution and actual avoidable fixed costs, with guardrails for on-time rate, cancellation, coverage and rider safety. Do not infer all fixed costs are avoidable.')
body('<b>Measure:</b> randomized targeted-fee holdout; primary KPI incremental total refund-adjusted variable contribution/user. Follow 4+ weeks after offer removal and track repeat retention and day frequency. Target positive full CM after fixed costs.')
section('Key risks')
body('Shared stores may cause interference; demand could shift to other stores or hours after closures. Repeat rate is conditional on adoption, not causal retention. Experiment ran for 8 weeks and tests fees, not launch availability; longer-term LTV is unknown. AOV and margins rely on stated cost assumptions, not inventory or staffing ledgers.')
small('Source: Zippto Night Owl dataset v1.1. All INR values use the literal cost sheet unless explicitly refund-adjusted. No projection of long-term profit from a short trial.')
page()
# 2 Cleaning
title('01 / Data quality and audit','Unit of analysis: one unique, non-test, delivered order; refunds applied to the parent order.')
table(['Stage / issue','Affected rows','Fix and resulting rows'],[
 ['Raw input','340,249','All raw rows, not unique deliveries.'],
 ['City aliases','102,359','13 labels → 4; trim/case-map Bangalore/BLR, Bombay, Gurgaon and Hyd. No rows removed.'],
 ['UTC timestamps','102,224','Legacy POS timestamps ending Z → IST (+05:30); app timestamps already IST. 17,710 raw night/day flags and 201 launch flags change.'],
 ['Duplicates','3,702','1,133 exact + 2,569 non-exact canonical copies. Validate equality after normalization, keep one per ID → 336,547.'],
 ['Test transactions','900 unique','917 raw flags; 870 delivered, 30 canceled after deduplication. Remove → 335,647.'],
 ['Canceled','8,661','Exclude; 326,986 delivered or refund rows remain.'],
 ['Refund rows','10,005','Strip -R suffix and left-join amount to parent. No orphan or over-refunds; 0 nonzero refund discounts. Do not count as deliveries.'],
 ['Clean delivered','316,981','Unique order IDs; zero missing delivered duration; zero conflicting duplicates.']
 ],[112,84,315])
section('Checks that protect the midnight window')
body('For example, 2026-10-16T19:08:59Z is 2026-10-17 00:38:59 IST. A UTC midnight test would misassign both date and hour. Apply conversion before week, launch, time-band and rider-rate calculations.')
body('All 28 stores, 240 riders, and 42,000 assigned customer IDs are valid and unique in dimensions; canonical order cities reconcile with customer/store/rider cities. Missing promo codes (280,899 raw rows) mean no code; do not drop these orders. Missing delivery minutes are expected for canceled/refund rows.')
body('Refund dates can be later than the purchase (including 23 Nov). Attribute refunds to the original purchase cohort and time band, not the refund event timestamp.')
small('Reconciliation: 340,249 - 3,702 - 900 - 8,661 - 10,005 = 316,981.')
page()
# 3 margin
title('02 / Unit economics','Launch window 28 Sep to 22 Nov 2026; nights = 00:00 <= local time < 04:00.')
body('<b>Net GMV</b> = gross GMV - linked refunds. <b>Cost-sheet net revenue</b> = 0.22 × (gross GMV - discount) + delivery fee. <b>Contribution</b> = net revenue - rider cost (IST hour) - packaging (INR 7/order) - fixed night store overhead.')
def economics_rows():
    ret=[]
    for key,g in e.groupby('time_band',sort=False):
        n=g.orders.sum()
        ret.append([key,num(n,0),num(g.gross_gmv.sum()/n),num(g.discounts.sum()/n),num(g.fees.sum()/n),
            num(g.net_revenue.sum()/n),num(g.rider_cost.sum()/n),num(g.packaging.sum()/n),num(g.store_cost.sum()/n),num(g.contribution.sum()/n)])
    return ret
table(['Band','Orders','AOV','Disc.','Fee','Revenue','Rider','Pack','Store','CM/order'],economics_rows(),[40,49,48,39,39,51,43,39,51,72])
body('Night variable CM = INR 48.71 per order, but allocated fixed cost is INR 70.23/order. 16 enabled stores × 56 dates × 2,300 = INR 20,60,800. Build a complete store-date calendar before joining orders; zero-order nights incur the same cost. There are 896 store-nights and 0 empty nights in this sample.')
section('City × hour band | delivered orders and contribution per order')
pv=e.pivot(index='city',columns='hour_band',values='contribution_per_order')
ct=e.pivot(index='city',columns='hour_band',values='orders')
bs=['00-04 Night','04-06 Early','06-22 Core','22-24 Late']
table(['City']+bs,[[city]+[f'{num(ct.loc[city,b],0)} / {num(pv.loc[city,b])}' if b in ct.columns and pd.notna(ct.loc[city,b]) else '0 / N/A' for b in bs] for city in pv.index],
      [103,102,102,102,102])
small('Each cell: order count / INR contribution per order. No 04:00–05:59 deliveries in the data; margin undefined. Full component breakdown available in outputs/unit_economics.csv.')
section('Sensitivity and break-even')
body('The cost sheet explicitly states its revenue formula without refund deductions. Deducting 22% of refunded GMV changes night CM to INR -24.36/order and day to INR +94.88/order. Both interpretations agree: night service is loss-making. SBEN01 (+0.25/order primary) is the only positive night store and not robust to refunds.')
body('At network average night variable CM of INR 48.71/order, a store needs ~47.2 orders/night to cover INR 2,300 vs actual 32.75. This assumes constant order economics and no congestion.')
page()
# Answer table: exact SQL with query line breaks, display formats
queries={int(q):s for q,s in re.findall(r'-- Q(\d+)\n(.*?;)',(B/'sql/answers.sql').read_text(),re.S)}
labels=['Delivered orders, all weeks','Net GMV by city, ranked','Night share, since launch','AOV, night/day','On-time %, night/day',
'CM/order, night/day','Worst night city','Night repeat rate','Refund rate, night/day','Duplicates removed','Raw UTC timestamps','Experiment frequency and lift']
values=[
 '316,981',
 '1 Bengaluru 32,123,771.74; 2 Mumbai 29,164,027.49; 3 Gurugram 17,017,372.66; 4 Hyderabad 16,815,852.52 (INR)',
 '16.8904% (29,343 / 173,726)',
 'Night INR 475.08; day INR 575.30',
 'Night 80.3122%; day 66.5840%',
 'Night INR -21.5218; day INR +97.1743',
 'Hyderabad INR -52.1431 / order',
 '85.7159% (7,687 / 8,968 buyers)',
 'Night 2.7188%; day 1.8104%',
 '3,702 (3,477 delivered; 123 refunds; 102 canceled)',
 '102,224 raw rows',
 'Free 0.746706 (15,754 / 21,098); control 0.650129 (13,589 / 20,902); lift +14.8550%'
]
for i,ids in enumerate([range(1,5),range(5,9),range(9,13)]):
    title(f'03 / Answer table ({i+1} of 3)','Exact SQLite queries; post view filters cleaned delivered orders since launch.')
    rows=[]
    for q in ids:
        wrapped='\n'.join('\n'.join(textwrap.wrap(line,48,break_long_words=False,break_on_hyphens=False,replace_whitespace=False)) if line.strip() else '' for line in queries[q].splitlines())
        rows.append([f'{q}. {labels[q-1]}',values[q-1],Preformatted(wrapped,styles['CodeX'])])
    table(['Question','Answer','SQL query'],rows,[95,127,289])
    small('Query definitions: orders = all clean delivered orders; post = since_launch=1; store_nights = full enabled-store calendar; assigned_users = all randomized users; raw_order_keys = original unfiltered IDs and timestamps.')
    page()
# experiment
title('04 / Experiment readout','Intention-to-treat (user-randomized): 21,098 free-delivery, 20,902 control, eight weeks.')
section('Assignment and balance')
body('Sample ratio mismatch test (50:50): p=.341; city distribution chi-square p=.492. Pre-launch orders/user 3.408 vs 3.414 (p=.826); pre-GMV p=.534. Pre-active share differs 86.82% vs 85.77% (p=.0017), tenure differs -2.95 days (p=.0088), both standardized differences &lt;0.031. Therefore balance is plausible but not perfect; covariate adjustment is reported.')
body('All delivered night orders in the treatment have fee 0; all in control have fee INR 25. All assigned users remain in the denominator, including non-buyers. No session data: conversion = probability of at least one delivered night order, not checkout conversion.')
section('Primary results | free minus control')
sel=[0,1,2,3,4,5,6,9,10,12,13,14]
rows=[]
for i in sel:
    r=eff.iloc[i];label=r.metric.replace(' (INR)','').replace(' (share of assigned users)','').replace(' (orders / assigned user)','').replace(' / assigned user','/user').replace(' contribution',' CM')
    if i in [0,5]:
        vals=[f'{100*r.free_delivery:.2f}%',f'{100*r.control:.2f}%',f'{100*r.difference:+.2f} pp',f'[{100*r.ci_low:+.2f}, {100*r.ci_high:+.2f}] pp']
    elif i in [1,6]:
        vals=[f'{r.free_delivery:.4f}',f'{r.control:.4f}',f'{r.difference:+.4f}',f'[{r.ci_low:+.4f}, {r.ci_high:+.4f}]']
    else: vals=[num(r.free_delivery),num(r.control),f'{r.difference:+.2f}',f'[{r.ci_low:+.2f}, {r.ci_high:+.2f}]']
    rows.append([label]+vals+[f'{r.p_value:.2g}' if r.p_value else '<1e-300'])
table(['Metric','Free','Control','Diff.','95% CI','p-value'],rows,[155,65,63,61,116,51])
small('CI: Welch unequal-variance customer-level means; AOV and per-order margin ratio-of-totals with customer influence-function delta-method. Two-sided nominal p-values; Holm-adjusted values in CSV. Allocated shared costs are accounting, not independent causal cost estimates. Frequency is primary; others exploratory.')
body('Adjusted regression (city, prior orders, GMV, baseline active, tenure; HC1 SE): frequency difference +0.09689 (95% CI 0.06725 to 0.12654); night variable CM/user -12.49 (95% CI -14.17 to -10.81). Day frequency remains inconclusive. The main interpretation is insensitive to baseline imbalance.')
page()
# novelty + decision
title('05 / Novelty and store decisions','The fee waiver lifts order frequency mainly early in the launch.')
story.append(chart_week())
rows=[]
for r in wk.itertuples():
    rows.append([r.week,f'{r.free_delivery:.4f}',f'{r.control:.4f}',f'{r.relative_lift_pct:+.2f}%',f'{r.difference:+.4f}',f'[{r.ci_low:+.4f}, {r.ci_high:+.4f}]'])
table(['Week','Free/user','Control/user','Lift','Diff.','95% CI'],rows,[45,82,82,77,85,140])
body('Compare each customer’s mean weekly orders in weeks 13-16 vs 9-12, then contrast groups: -0.01192 orders/user/week (95% CI -0.01593 to -0.00792; p=5.47e-9). This is consistent with fading novelty, not proof of lasting habit. Week 16 effect is -0.00002 (CI includes zero).')
section('Where to pilot cost reductions')
table(['Store / city','Night orders/night','Break-even/night','CM/order'],[[r.store_id+' / '+r.city,num(r.actual_orders_per_night),num(r.breakeven_orders_per_night),num(r.cm_per_order)] for r in st.iloc[[0,1,2,3,4,-1]].itertuples()],[171,113,113,114])
small('Break-even = fixed store-night cost / observed variable CM per order. Store capacity and radius constraints may make incremental volumes unrealistic. Test operational interventions before closures.')
page()
# Bonus and AI
title('06 / Bonus analyses and AI judgment','Transparent limitations; reproducible methods and dashboard checks.')
section('Do night customers also order during the day?')
body('Night adopters (8,968): 3.4391 day orders/user; non-adopters (33,032): 3.4373. Night adopters had slightly more pre-launch orders (3.454 vs 3.399). Within pre-order-count strata, day engagement does not consistently favor adopters. Observational selection prevents causal inference. The randomized waiver effect on day orders/user is +0.03263 (95% CI -0.02598 to +0.09124, p=.276), so we cannot claim day habit spillover.')
section('Four-week night demand forecast')
body('Use network weekly delivered night orders, weeks 9-16. Compare last value, expanding mean and linear trend with rolling one-step forecasts at four origins. MAE: 55.0, 149.7 and 118.1 orders respectively. Select last-value baseline. Only eight observed weeks; scenario range is +/- 2× MAE, not a calibrated 95% prediction interval.')
table(['Forecast week','Night orders','Illustrative low','Illustrative high'],[[r.week,r.forecast_orders,r.low_scenario,r.high_scenario] for r in pd.read_csv(O/'forecast.csv').itertuples()],[125,125,130,131])
section('Dashboard and ask-the-data')
body('Streamlit dashboard source and derived metric inputs are included. Filters: city, IST hour band, week range, treatment; exact selected-order repeat rate uses pseudonymous customer counts. Drill down to city/hour, store, hour or weekly assignment. Experiment/forecast tabs deliberately retain full cohorts. Ask-the-data routes approved metric keywords to filtered computations; it is deterministic, not an unconstrained LLM.')
section('AI use, error, and checks')
body('AI helped inspect schema, generate pandas cleaning, SQLite queries, treatment statistics, dashboard and report. An early AI exploration used exact-row matching and found 1,133 duplicate rows. That would be wrong as the final deduplication answer: canonicalized city/date comparisons confirmed 3,702 duplicate IDs, so the pipeline validates canonical equality before removal. The -R parent mapping was also verified and enforced.')
body('Verification: raw-to-clean reconciliation; id uniqueness; timezone/source agreement; refund parent match and amount bounds; dimension joins; all assignment IDs included; fixed-cost reconciliation; direct SQLite answer queries; dashboard total and 4 filtered slices compared to independent SQL. Streamlit AppTest checked default metrics and tabs. Submitter should rerun tests, personally review code and explain decisions in the walkthrough.')
page()
title('07 / What would break even?', 'Decision worksheet  |  56 nights, 16 stores, 42,000 assigned users')
from strategy import policies,portfolio
from dashboard_logic import load
m,_=load()
sizes={r['experiment_group']:r['assigned_users'] for r in json.loads((O/'answers.json').read_text())['12']}
base=policies(m,sizes)
sens=policies(m,sizes,True)
section('1  /  Change the delivery fee policy')
table(['Eight-week policy','Orders','Variable CM','After fixed costs','After refunds too'],[[r.Policy,num(r.Orders,0),num(r['Variable CM'],0),num(r['Net contribution'],0),num(sens.iloc[i]['Net contribution'],0)] for i,r in base.iterrows()],[105,60,105,115,126])
body('All amounts are INR. Multiply each arm’s night variable contribution per assigned user by 42,000 and subtract INR 2,060,800 once. The observed row uses actuals. The two rollout estimates assume unchanged capacity, customer mix and behaviour. Only the fee waiver was randomized.')
section('2  /  Identify the remaining gap')
body('At the current fee mix, each order contributes INR 48.71 before store costs. The network averages 32.75 orders per store-night against 47.22 needed. At the same order mix and costs, volume must grow 44.18%. Under the paid scenario the gap shrinks to 17.87% of fixed costs, or 21.65% after refunds.')
section('3  /  Stress-test a fee increase')
rows=[]
for change in [0,-5,-10,-15,-20]:
    q=portfolio(m,fee=10,demand=change,fixed=20)
    rows.append([str(change)+'%',num(q.volume.sum(),0),num(q.cm.sum(),0),str(int(q.cm.ge(0).sum()))+' / 16'])
table(['Volume change','Orders','Contribution (INR)','Stores covering costs'],rows,[110,95,145,161])
body('This separate scenario adds INR 10 to the observed mean fee per order and assumes 20% of store costs can be saved. At unchanged product mix even a modest demand drop can reverse the result. The table tests assumptions and does not estimate price elasticity.')
section('4  /  Set the pilot decision in advance')
body('Start with comparable stores in Bengaluru. Randomize matched operating nights within weekday, keep pricing fixed during the staffing test and measure refund-adjusted contribution per catchment-night including neighbouring stores. Track displaced orders, rider workload, cancellations and on-time delivery. Expand only if savings persist without service deterioration.')
# footer
def draw(canvas,doc):
    canvas.setStrokeColor(teal);canvas.line(42,802,553,802)
    canvas.setFont('Helvetica',8);canvas.setFillColor(gray);canvas.drawString(42,28,'ZIPPTO  /  NIGHT OWL     •     DATA ANALYTICS     •     STUDY WEEKS 1–16')
    canvas.drawRightString(553,28,str(doc.page))
doc=SimpleDocTemplate(str(B/'Zippto_Night_Owl_Report.pdf'),pagesize=A4,rightMargin=42,leftMargin=42,topMargin=53,bottomMargin=45,title='Zippto Night Owl | Decision Report',author='Data analytics submission')
doc.build(story,onFirstPage=draw,onLaterPages=draw)
print('Report generated')
