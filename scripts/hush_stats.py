# -*- coding: utf-8 -*-
"""HUSH.GG 통계 빌드 (GitHub Actions용) — data/games.json → 사이트 데이터
엑셀 파이프라인(build18.py)과 같은 계산: CP v2 · ELO v3(50경기까지 고정) · 선수/챔피언 집계
"""
import json, os, sys
from collections import defaultdict, OrderedDict
HERE=os.path.dirname(os.path.abspath(__file__)); DATA=os.path.join(HERE,'..','data')
def nm_fix(n): return n
K=20;DIV=400;ALPHA=0.25;M=0.30;BETA=0.10;S=5
# ELO 개인 활약(CP) 보정 강화: 57경기부터 0.25→0.60 (2026-12-06 이명우 확정 · 테스트 기간 · 지난 경기는 그대로)
ALPHA2=0.60; ALPHA2_FROM=1   # 2026-12-14: 1경기부터 소급 (이명우 확정)
# 하루 시리즈(같은 날·같은 팀 구성) 가중치: 57경기부터 (2026-12-06 이명우 확정)
#  2:0 완승 → 2번째 판 승·패 모두 ×1.1 / 2:1 역전(패-승-승) → 3번째 판 승 ×1.25, 패 ×1.15
#  연승·연패 배율 × 시리즈 배율 합계 상한 ×1.8
# ELO 기대 승률 = 시딩(밸런스 점수) 예상 승률 (2026-12-06 이명우 확정 · A안) — 매칭 기준과 점수 기준 통일
#  data/seeding.json 에 그날 시딩 값이 있으면 사용, 없으면 50:50 · 56경기까지는 기존(양 팀 ELO 평균) 그대로
SEED_EW_FROM=1   # 2026-12-14: 1경기부터 소급 — 시딩 기록 없는 판은 50:50 (이명우 확정)
_SEEDP=os.path.join(DATA,'seeding.json'); SEEDING=json.load(open(_SEEDP,encoding='utf-8')) if os.path.exists(_SEEDP) else {}
SERIES_FROM=1;  # 2026-12-14 소급
SER_SWEEP=1.10; SER_CB_W=1.25; SER_CB_L=1.15; MULT_CAP=1.8
# 배치 시스템 (2026-12-14 이명우 확정 · 1경기부터 소급)
#  1차 배치: 첫 5판 ×2.0 / 2차 준배치: 6~20판 ×1.5 / 21판째부터 ×1.0
#  연승·시리즈 배율 상한(1.8)과 별개로 곱함
PLACE_N=5; PLACE_M=2.0; SEMI_N=20; SEMI_M=1.5
def place_mult(played): return PLACE_M if played<PLACE_N else SEMI_M if played<SEMI_N else 1.0
def clamp(v,lo,hi):return max(lo,min(hi,v))
GAMESRC=json.load(open(os.path.join(DATA,'games.json'),encoding='utf-8'))
NG=len(GAMESRC)
# ── 정규화 경기 → 엑셀과 같은 행 구조(PS) · 블록 구조 ──
PS=[]; blocks=[]
POSO=['TOP','JUG','MID','ADC','SUP']
for g in GAMESRC:
    mn,sc=g['mn'],g['sc']; m=mn+sc/60
    t1win=g['t1'][0]['vd']=='승'
    win,lose=(g['t1'],g['t2']) if t1win else (g['t2'],g['t1'])
    rows=[]
    for team,res in ((win,'승'),(lose,'패')):
        tk=sum(p['k'] for p in team); td=sum(p['dmg'] for p in team)
        for p in sorted(team,key=lambda p:POSO.index(p['pos'])):
            r=[None]*46
            r[0]=int(g['date'].replace('.','')); r[4]=mn; r[6]=sc; r[8]=p['pos']; r[9]=p['name']; r[10]=p['champ']; r[11]=res
            r[13],r[14],r[15]=p['k'],p['d'],p['a']; r[16]=p['vs']; r[17]=p['dmg']; r[18]=p['dt']; r[19]=p['gold']; r[20]=p['cc']; r[21]=p['piwa']
            r[34]=p['vs']/m; r[35]=p['dmg']/m; r[36]=p['dmg']/td if td else 0; r[37]=(p['k']+p['a'])/tk if tk else 0
            r[38]=p['dmg']/p['gold'] if p['gold'] else 0; r[39]=p['gold']/m; r[40]=p['dt']/m; r[41]=p['cc']/m; r[42]=p['piwa']/m*10
            r[43]=(p['k']+p['a'])/p['d'] if p['d'] else 99
            if p.get('dv'): r[34:44]=p['dv']
            r[44]=p['mit']/m if isinstance(p.get('mit'),(int,float)) else None; r[45]=g['no']   # 엑셀 시절 경기: 엑셀 계산값 그대로 (골드 이상값 보정 등 재현)
            rows.append(r)
    PS+=rows
    pr=[]
    for i in range(5):
        r=[None]*40
        if i<len(g['t1']):
            a=g['t1'][i]; r[0],r[1],r[2],r[3],r[5],r[6],r[7],r[8],r[9],r[10],r[11],r[12],r[28]=a['pos'],a['name'],a['champ'],a['vd'],a['k'],a['d'],a['a'],a['vs'],a['dmg'],a['dt'],a['gold'],a['cc'],a['cs']
        if i<len(g['t2']):
            b=g['t2'][i]; r[14],r[15],r[16],r[17],r[19],r[20],r[21],r[22],r[23],r[24],r[25],r[26],r[29]=b['pos'],b['name'],b['champ'],b['vd'],b['k'],b['d'],b['a'],b['vs'],b['dmg'],b['dt'],b['gold'],b['cc'],b['cs']
        pr.append(r)
    for j,bn in enumerate(g.get('bans',[])[:10]): pr[0][30+j]=bn
    blocks.append((r[0] if False else int(g['date'].replace('.','')),mn,sc,pr))
DATE_FIX={}
# ═══ CP v2 (파이프라인 직접 계산 · 2026-11-13 이명우 확정) ═══
# 엑셀 CP 열(33)은 쓰지 않고 아래 공식으로 다시 계산해 r[33]에 덮어씀.
#  ① 기준값 = 내전 전체 포지션별 평균 (매 업데이트 자동 갱신, 2020 고정값 폐지)
#  ② 항목별 상한: 기준값 × 배수에서 만점 (DPM·CCPM·DTPM·PiWA ×2, VSPM ×1.75, DPG ×2.1, KP는 100%)
#  ③ PiWA 포지션별 기준 (엑셀 수식의 탑 기준 고정 오류 수정)
#  ④ 생존(데스) 항목 추가: 덜 죽을수록 점수 (데스가 평균의 2배면 0점)
#  ⑤ KP 가중치 상향 (정글 0.75 · 미드 0.5 · 원딜 0.75 · 서폿 1.0)
#  ⑥ 포지션별 가중치 총합 7로 통일 · 전체 스케일 1.2608 고정 (기존 CP와 비슷한 숫자대)
#  ⑦ 챔프별 수동 보정: USE_CHAMP_ADJ로 켜고 끔 (기본 끔)
CPW={'TOP':dict(DPM=2,VSPM=1.25,KP=0.5,CCPM=1,DTPM=0.75,DPG=0.5,PIWA=0.5,DEATH=0.5),
     'JUG':dict(DPM=1.5,VSPM=2,KP=0.75,CCPM=0.75,DTPM=0.5,DPG=0.25,PIWA=0.75,DEATH=0.5),
     'MID':dict(DPM=2.5,VSPM=1.75,KP=0.5,CCPM=0.5,DTPM=0.5,DPG=0.75,PIWA=0.5,DEATH=0.5),
     'ADC':dict(DPM=2.75,VSPM=1.5,KP=0.75,CCPM=0.5,DTPM=0.25,DPG=0.75,PIWA=0.5,DEATH=0.5),
     'SUP':dict(DPM=1,VSPM=2.5,KP=1.0,CCPM=1,DTPM=0.5,DPG=0.5,PIWA=0.75,DEATH=0.5)}
CPMULT=dict(DPM=2,VSPM=1.75,CCPM=2,DTPM=2,DPG=2.1,PIWA=2,D=2)
CP_SCALE=1.2608
USE_CHAMP_ADJ=False
CHAMP_ADJ={"마오카이":-0.15,"애쉬":-0.1,"유미":0.05,"바드":-0.05,"카르마":0.05,"룰루":0.05,"모르가나":-0.15,"피오라":0.1,"샤코":-0.1,"벨코즈":-0.05,"브라움":-0.05,"오공":0.1,"케이틀린":0.05,"럭스":-0.05,"레오나":-0.05,"모데카이저":0.05,"클레드":0.05,"람머스":0.05,"사일러스":0.05,"판테온":0.05,"세나":-0.1,"갱플랭크":0.05,"리 신":0.1}
def _cpstats(r):
    # CCPM은 원본 CC초에서 직접 계산 — 녹턴은 궁 시야차단이 CC로 과대 집계돼 1/5 보정 (엑셀 수식에 의존하지 않음)
    _m=r[4]+(r[6]/60 if isinstance(r[6],(int,float)) else 0)
    _cc=(r[20]/_m if _m else 0)/(5 if r[10]=='녹턴' else 1)
    return dict(DPM=r[35],VSPM=r[34],KP=r[37],CCPM=_cc,DTPM=r[40],DPG=r[38],PIWA=r[42],D=r[14])
_CPROWS=PS[:NG*10]
_CPAVG={}
for _p in ['TOP','JUG','MID','ADC','SUP']:
    _rs=[_cpstats(r) for r in _CPROWS if r[8]==_p]
    _CPAVG[_p]={k:(sum(x[k] for x in _rs)/len(_rs) if _rs else 1) for k in ['DPM','VSPM','KP','CCPM','DTPM','DPG','PIWA','D']}
# ── 피해 경감(MIT) 반영: 51경기부터 (2026-11-26 이명우 확정 — 이전 경기 CP는 그대로) ──
#  받은 딜(DTPM) 가중치 일부를 '분당 피해 경감'으로 옮김 → 포지션별 가중치 총합은 그대로(점수대 유지)
CP_MIT_FROM=50
MIT_SPLIT={'TOP':(0.4,0.35),'JUG':(0.3,0.2),'MID':(0.35,0.15),'ADC':(0.15,0.1),'SUP':(0.3,0.2)}   # (DTPM, MIT)
_MITAVG={}
for _p in ['TOP','JUG','MID','ADC','SUP']:
    _ms=[r[44] for r in _CPROWS if r[8]==_p and isinstance(r[44],(int,float))]
    _MITAVG[_p]=sum(_ms)/len(_ms) if _ms else 0
def cp_v2(r):
    p=r[8]; s=_cpstats(r); w=dict(CPW[p]); a=_CPAVG[p]; sc=7.0/sum(w.values()); v=0
    use_mit = r[45] and r[45]>CP_MIT_FROM and isinstance(r[44],(int,float)) and _MITAVG[p]
    if use_mit:
        w['DTPM'],wm=MIT_SPLIT[p]
        v+=wm*sc*min(r[44]/(2*_MITAVG[p]),1.0)
    for key in ['DPM','VSPM','CCPM','DTPM','DPG','PIWA']:
        v+=w[key]*sc*(min(s[key]/(CPMULT[key]*a[key]),1.0) if a[key] else 0)
    v+=w['KP']*sc*min(s['KP'],1.0)
    v+=w['DEATH']*sc*(1-min(s['D']/(CPMULT['D']*a['D']),1.0) if a['D'] else 1)
    v*=CP_SCALE
    if USE_CHAMP_ADJ and r[10] in CHAMP_ADJ: v*=1+CHAMP_ADJ[r[10]]
    return v
for r in _CPROWS: r[33]=cp_v2(r)
# ═══ CP v3 (57경기부터 · 2026-12-06 이명우 확정 — 지난 경기 CP는 그대로) ═══
#  CP = 기존 CP v2 × 75% + API 운영 지표 점수 × 25%
#  API 지표(같은 포지션 평균·표준편차 대비, ±2σ에서 자름): 라인전(15분 골드+경험치/2 차) · 오브젝트(용·전령·바론×2·포탑 관여×0.5)
#   · 시야 장악(분당 제어 와드×2+와드 제거) · 적 묶기(분당) · 사망 시간(분당, 짧을수록 좋음)
#  포지션별 비중: 탑·미드 라인전, 정글 오브젝트, 원딜 라인전·오브젝트, 서폿 시야를 중시
#  API 점수 0~1 을 'CP 전체 평균 × 2' 스케일로 바꿔 섞음 → CP 숫자대 유지
CP_V3_FROM=57; CP_V3_SHARE=0.25
CP3W={'TOP':dict(lane=1,obj=.6,vis=.4,pick=.6,dead=.4),'JUG':dict(lane=.6,obj=1.2,vis=.6,pick=.4,dead=.2),
      'MID':dict(lane=1,obj=.6,vis=.4,pick=.6,dead=.4),'ADC':dict(lane=1,obj=.8,vis=.4,pick=.2,dead=.6),
      'SUP':dict(lane=.6,obj=.6,vis=1.2,pick=.4,dead=.2)}
_APIP=os.path.join(DATA,'api_details.json')
_API=json.load(open(_APIP,encoding='utf-8')) if os.path.exists(_APIP) else {}
def _api_feats(no,name):
    a=_API.get(str(no))
    if not a: return None
    q=next((x for x in a['p'] if x.get('n')==name),None)
    if not q: return None
    m=a['dur']/60 or 1
    return dict(lane=(q.get('gd15') or 0)+(q.get('xpd15') or 0)*0.5,
                obj=(q.get('drg') or 0)+(q.get('her') or 0)+(q.get('bar') or 0)*2+(q.get('tk') or 0)*0.5,
                vis=((q.get('cw') or 0)*2+(q.get('wk') or 0))/m, pick=(q.get('imm') or 0)/m, dead=(q.get('tdd') or 0)/m,
                # 2026-12-14 확장 API (CP v3b · CP_V3B_FROM 경기부터): 라인전 우위 판정·최대 CS/레벨 차, 수적 열세 킬·구출·CC 버티기, 제어 와드 유지·20분 전 와드 제거
                lane2=(q.get('lpa') or 0)+(q.get('mcs') or 0)/50+(q.get('mlv') or 0)/5,
                clu=(q.get('onk') or 0)+(q.get('sav') or 0)*0.5+(q.get('s3i') or 0)*0.1,
                vis2=(q.get('cwc') or 0)+(q.get('wt20') or 0)/10)
_F3=[(r,_api_feats(r[45],r[9])) for r in _CPROWS]
_F3=[(r,f) for r,f in _F3 if f]
_ST3={}
for _p in POSO:
    _fs=[f for r,f in _F3 if r[8]==_p]
    _ST3[_p]={}
    for k in ('lane','obj','vis','pick','dead','lane2','clu','vis2'):
        if not _fs: _ST3[_p][k]=(0,1); continue
        mu=sum(f[k] for f in _fs)/len(_fs); sd=(sum((f[k]-mu)**2 for f in _fs)/len(_fs))**0.5 or 1
        _ST3[_p][k]=(mu,sd)
_CPREF=sum(r[33] for r in _CPROWS)/len(_CPROWS) if _CPROWS else 4.5
# CP v3b (2026-12-14 이명우 확정 · 다음 경기부터): API 점수 25% 안에 확장 지표 추가 — 지난 경기 CP는 그대로
CP_V3B_FROM=60
def _w3(pos,no):
    w=dict(CP3W[pos])
    if no>=CP_V3B_FROM: w.update(lane2=w['lane']*0.5, vis2=w['vis']*0.5, clu=0.4)
    return w
for r,f in _F3:
    if r[45] and r[45]>=CP_V3_FROM:
        w=_w3(r[8],r[45]); tot=sum(w.values()); sc=0
        for k,wk in w.items():
            mu,sd=_ST3[r[8]][k]; z=(f[k]-mu)/sd
            if k=='dead': z=-z
            sc+=wk*(clamp(z,-2,2)+2)/4
        r[33]=r[33]*(1-CP_V3_SHARE)+(sc/tot)*2*_CPREF*CP_V3_SHARE
def mins(r):return r[4]+(r[6]/60 if isinstance(r[6],(int,float)) else 0)
cs_map={}
for gi,(_,_,_,pr) in enumerate(blocks):
    for r in pr:
        if r[1]:cs_map[(gi,nm_fix(r[1]))]=r[28]
        if r[15]:cs_map[(gi,nm_fix(r[15]))]=r[29]
games=[]
for gi in range(NG):
    ch=PS[gi*10:(gi+1)*10]
    wins=[(r[9],r[33]) for r in ch if r[11]=='승']
    loses=[(r[9],r[33]) for r in ch if r[11]=='패']
    cps=[r[33] for r in ch if isinstance(r[33],(int,float))]
    games.append((wins,loses,sum(cps)/len(cps) if cps else 0))
# 시리즈 판별용: 경기별 (날짜, 이긴 팀 구성, 진 팀 구성)
GKEY=[(GAMESRC[gi]['date'],frozenset(n for n,_ in games[gi][0]),frozenset(n for n,_ in games[gi][1])) for gi in range(NG)]
def series_mult(gi):
    """(승팀 배율, 패팀 배율) — 이 판으로 시리즈가 결정될 때만 1이 아님"""
    d,W,L=GKEY[gi]; seq=[]  # 이 판 승팀 기준 같은 날·같은 구성 이전 경기 결과
    j=gi-1
    while j>=0 and GKEY[j][0]==d and {GKEY[j][1],GKEY[j][2]}=={W,L}:
        seq.insert(0,'W' if GKEY[j][1]==W else 'L'); j-=1
    if seq==['W']: return SER_SWEEP,SER_SWEEP
    if seq==['L','W']: return SER_CB_W,SER_CB_L
    return 1.0,1.0
elo=defaultdict(lambda:1000.0);played=defaultdict(int);streak={};hist=defaultdict(lambda:[1000])
# ELO_FREEZE: 50경기까지의 ELO는 기존 값 고정 (2026-11-25 이명우 확정 — API 교정으로 수치가 바뀌어도 ELO는 유지)
#  · 고정 대상 = elo_frozen50.json 에 있는 선수 (11/19 대타 교정 대상 게스트 6명은 제외 → 새로 계산)
#  → 2026-12-14 배치 시스템 소급으로 고정 해제 (이명우 확정). 파일은 기록용으로 남김
_FZ=None
for _gix,(wins,loses,cp_avg) in enumerate(games):
    _A=ALPHA2 if _gix+1>=ALPHA2_FROM else ALPHA
    if _FZ and _gix==_FZ['after']:
        for _n,_h in _FZ['hist'].items(): elo[_n]=float(_h[-1]); hist[_n]=list(_h)
        for _n,_st in _FZ['streak'].items(): streak[_n]=tuple(_st)
    wA=sum(elo[n] for n,_ in wins)/5;lA=sum(elo[n] for n,_ in loses)/5
    eW=1/(1+10**((lA-wA)/DIV))
    if _gix+1>=SEED_EW_FROM:
        _sd=SEEDING.get(GAMESRC[_gix]['date']); eW=0.5
        if _sd:
            _wn={n for n,_ in wins}; _oa=len(_wn&set(_sd['a'])); _ob=len(_wn&set(_sd['b']))
            if _oa!=_ob: eW=(_sd['expA'] if _oa>_ob else 100-_sd['expA'])/100
    _sw,_sl=series_mult(_gix) if _gix+1>=SERIES_FROM else (1.0,1.0)
    for n,cp in wins:
        perf=clamp((cp-cp_avg)/cp_avg*_A,-M,M) if cp_avg>0 and isinstance(cp,(int,float)) else 0
        st=streak.get(n,('',0));sc=(1+min(st[1]-1,S)*BETA) if st[0]=='W' and st[1]>=2 else 1.0
        sc=min(sc*_sw,MULT_CAP)
        elo[n]+=K*(1-eW)*(1+perf)*sc*place_mult(played[n])
    for n,cp in loses:
        perf=clamp((cp-cp_avg)/cp_avg*_A,-M,M) if cp_avg>0 and isinstance(cp,(int,float)) else 0
        st=streak.get(n,('',0));sc=(1+min(st[1]-1,S)*BETA) if st[0]=='L' and st[1]>=2 else 1.0
        sc=min(sc*_sl,MULT_CAP)
        elo[n]+=K*(0-(1-eW))*(1-perf)*sc*place_mult(played[n])
    for n,_ in wins+loses: played[n]+=1
    for n,_ in wins:
        st=streak.get(n,('',0));streak[n]=('W',st[1]+1 if st[0]=='W' else 1);hist[n].append(round(elo[n]))
    for n,_ in loses:
        st=streak.get(n,('',0));streak[n]=('L',st[1]+1 if st[0]=='L' else 1);hist[n].append(round(elo[n]))
if _FZ and len(games)==_FZ['after']:
    for _n,_h in _FZ['hist'].items(): elo[_n]=float(_h[-1]); hist[_n]=list(_h)
ELO_FINAL={n:round(v) for n,v in elo.items()}
by=defaultdict(list);order=[]
for gi in range(NG):
    for r in PS[gi*10:(gi+1)*10]:
        if r[9] not in by:order.append(r[9])
        by[r[9]].append((gi,r))
def mean(xs):return sum(xs)/len(xs) if xs else 0
PLAYERS=OrderedDict()
for nm in order:
    recs=by[nm];rows=[r for _,r in recs];n=len(rows)
    wins=sum(1 for r in rows if r[11]=='승')
    posc=defaultdict(int)
    for r in rows:posc[r[8]]+=1
    pos=max(posc.items(),key=lambda x:x[1])[0]
    cps=[r[33] for r in rows]
    gpm=mean([r[19]/mins(r) for r in rows]);dpg=mean([r[17]/r[19] for r in rows if r[19]])
    css=[cs_map[(gi,nm)]/mins(r) for gi,r in recs if isinstance(cs_map.get((gi,nm)),(int,float)) and mins(r)]
    sk=sum(r[13] for r in rows);sd=sum(r[14] for r in rows);sa=sum(r[15] for r in rows)
    champ=OrderedDict()
    for r in rows:
        c=r[10]
        if c not in champ:champ[c]={"games":0,"wins":0,"k":0,"d":0,"a":0}
        champ[c]["games"]+=1;champ[c]["wins"]+=(1 if r[11]=='승' else 0)
        champ[c]["k"]+=r[13];champ[c]["d"]+=r[14];champ[c]["a"]+=r[15]
    most=sorted(champ.items(),key=lambda x:-x[1]["games"])
    PLAYERS[nm]={"name":nm,"pos":pos,"games":n,"wins":wins,"losses":n-wins,"wr":round(wins/n*100),
      "elo":ELO_FINAL[nm],
      "kda":round((sk+sa)/sd,2) if sd else float(sk+sa),
      "k":round(mean([r[13] for r in rows]),1),"d":round(mean([r[14] for r in rows]),1),"a":round(mean([r[15] for r in rows]),1),
      "dpm":round(mean([r[35] for r in rows])),"vspm":round(mean([r[34] for r in rows]),2),
      "kp":round(mean([r[37] for r in rows])*100),"dtpm":round(mean([r[40] for r in rows])),
      "gpm":round(gpm),"ccpm":round(mean([r[41] for r in rows]),2),"dpg":round(dpg,2),
      "piwa":round(mean([r[42] for r in rows]),2),"dpmPct":round(mean([r[36] for r in rows])*100,1),
      "cs_per_min":round(mean(css),1) if css else 0,
      "cp_avg":round(mean(cps),2),"cp_best":round(max(cps),2),"cp_worst":round(min(cps),2),
      "champPool":len(champ),
      "mostChamps":[[c,d] for c,d in most]}
GAMES=[];DETAILS=[];MATCHUPS=[];BANS_ALL=[]
for gi,(date,mn,sc_,pr) in enumerate(blocks):
    dstr=f"{str(date)[:4]}.{str(date)[4:6]}.{str(date)[6:]}"
    dstr=DATE_FIX.get(gi+1,dstr)
    tstr=f"{mn:02d}:{sc_:02d}";dur=round(mn+sc_/60,2)
    t1=[];t2=[]
    for r in pr:
        if r[1]:t1.append(dict(pos=r[0],name=nm_fix(r[1]),champ=r[2],vd=r[3],k=r[5],d=r[6],a=r[7],vs=r[8],dmg=r[9],dt=r[10],gold=r[11],cc=r[12],cs=r[28]))
        if r[15]:t2.append(dict(pos=r[14],name=nm_fix(r[15]),champ=r[16],vd=r[17],k=r[19],d=r[20],a=r[21],vs=r[22],dmg=r[23],dt=r[24],gold=r[25],cc=r[26],cs=r[29]))
    t1win=t1[0]['vd']=='승'
    win,lose=(t1,t2) if t1win else (t2,t1)
    bans=[pr[0][c] for c in range(30,40) if pr[0][c]]
    BANS_ALL.append(bans)
    GAMES.append({"no":gi+1,"date":dstr,"time":tstr,
      "win":[f"{p['name']}({p['pos']})" for p in win],"lose":[f"{p['name']}({p['pos']})" for p in lose],
      "winChamps":[p['champ'] for p in win],"loseChamps":[p['champ'] for p in lose],"bans":bans,"blueWin":t1win})
    psmap={r[9]:r for r in PS[gi*10:(gi+1)*10]}
    dps=[]
    for p in (win+lose):
        r=psmap[p['name']]
        dps.append({"name":p['name'],"pos":p['pos'],"champ":p['champ'],
          "team":"win" if p in win else "lose","k":p['k'],"d":p['d'],"a":p['a'],"vs":p['vs'],
          "dmg":p['dmg'],"dt":p['dt'],"gold":p['gold'],"cc":p['cc'],"cs":p['cs'],
          "cp":round(r[33],2),"dpm":round(r[35],0),"kda":round(r[43],2),"piwa":round(r[42],2)})
    DETAILS.append({"no":gi+1,"date":dstr,"durMin":dur,"players":dps})
    wB={p['pos']:p['champ'] for p in win};lB={p['pos']:p['champ'] for p in lose}
    for po in ['TOP','JUG','MID','ADC','SUP']:
        if po in wB and po in lB:MATCHUPS.append({"pos":po,"win":wB[po],"lose":lB[po]})
cagg=defaultdict(list)
for gi in range(NG):
    for r in PS[gi*10:(gi+1)*10]:cagg[r[10]].append((gi,r))
CHAMP_STATS=OrderedDict()
for c,recs in cagg.items():
    rows=[r for _,r in recs]
    css=[cs_map[(gi,r[9])]/mins(r) for gi,r in recs if isinstance(cs_map.get((gi,r[9])),(int,float))]
    CHAMP_STATS[c]={"pos":__import__("collections").Counter([r[8] for r in rows]).most_common(1)[0][0],
      "players":sorted(set(r[9] for r in rows)),
      "dpm":round(mean([r[35] for r in rows])),"vspm":round(mean([r[34] for r in rows]),2),
      "kp":round(mean([r[37] for r in rows])*100),"dtpm":round(mean([r[40] for r in rows])),
      "gpm":round(mean([r[19]/mins(r) for r in rows])),"ccpm":round(mean([r[41] for r in rows]),2),
      "dpg":round(mean([r[17]/r[19] for r in rows if r[19]]),2),
      "piwa":round(mean([r[42] for r in rows]),2),"dpmPct":round(mean([r[36] for r in rows])*100,1),
      "cp":round(mean([r[33] for r in rows]),2),
      "cs_per_min":round(mean(css),1) if css else 0}
json.dump({"PLAYERS":PLAYERS,"GAMES":GAMES,"GAME_DETAILS":DETAILS,"MATCHUPS":MATCHUPS,
  "CHAMP_STATS":CHAMP_STATS,"ELO_HISTORY":{n:hist[n] for n in order},"NG":NG},
  open(sys.argv[1] if len(sys.argv)>1 else 'build.json','w',encoding='utf-8'),ensure_ascii=False)
print(f"빌드: {len(PLAYERS)}명 / {NG}게임")
