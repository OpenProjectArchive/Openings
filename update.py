"""미국·유럽·한국·동아시아 회사 채용 공고 수집기. 실행: python update.py
site/jobs.json, site/meta.json, state.json 을 갱신하고 마지막 줄에 JSON 요약을 출력한다.
한 회사가 막히면(429 등) 재시도로 몰아붙이지 않고 이전 데이터를 최대 14일 유지한다.
Meta 는 robots.txt 가 자동 수집을 금지하므로 사이트에 접속하지 않는다.
대신 웹 검색으로 찾은 공고를 meta_found.json ([[제목, 링크, 위치 또는 ""], ...]) 에 적어 두면 합친다(30일 보관)."""
import json,re,time,html,datetime,collections,sys,os
import urllib.request as u
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor as T
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.stdout.reconfigure(encoding='utf8')
td=datetime.date.today()
def raw(url,data=None,t=40):
    r=u.Request(url,data=json.dumps(data).encode() if data else None,headers={'User-Agent':'Mozilla/5.0','Content-Type':'application/json','Accept':'application/json, text/html'})
    return u.urlopen(r,timeout=t).read().decode('utf8','replace')
def get(*a): return json.loads(raw(*a))
def txt(s): return re.sub(r'\s+',' ',re.sub(r'<[^>]+>',' ',html.unescape(html.unescape(s or ''))))
NEG=re.compile(r"(not|unable|cannot|can't|won't|without)[^.]{0,60}sponsor|sponsorship (is )?(not|un)",re.I)
POS=re.compile(r"(do|will|can|may|able to|offer|provide)[^.]{0,30}sponsor|sponsorship (is )?available",re.I)
US=re.compile(r"\bU\.?S\.? ([Cc]itizen|CITIZEN|[Pp]erson|[Nn]ational\b)|\bITAR\b|[Ss]ecurity [Cc]learance|United States [Cc]itizen")
SP=re.compile(r'(?<=[a-z\)][.!?])\s+')
def cut(m,t): return ('…' if m.start()>110 else '')+t[max(0,m.start()-110):m.end()+130].strip()
def tag(t):
    r=None
    for s in SP.split(t):
        if re.search('visa|sponsor',s,re.I) and not re.search('export',s,re.I):
            m=NEG.search(s)
            if m and re.search('visa|sponsorship|work authori|immigration',s,re.I): return ['no',cut(m,s)]
        m=US.search(s)
        if m and not re.search('without regard|equal opportunity|discriminat|benefit',s,re.I): r=['us',cut(m,s)]
        elif r is None and re.search('visa|immigration',s,re.I):
            m=POS.search(s)
            if m: r=['yes',cut(m,s)]
    return r

day=lambda s: time.strftime('%Y-%m-%d',time.gmtime(s)) if s else ''
# 각 함수는 [제목, 위치, 링크, 날짜, 본문 또는 None] 목록을 돌려준다
def gh(b): return [[j['title'],j['location']['name'],j['absolute_url'],(j.get('first_published') or j.get('updated_at') or '')[:10],txt(j['content'])] for j in get(f'https://boards-api.greenhouse.io/v1/boards/{b}/jobs?content=true')['jobs']]
def ghx(b): return [[j['title'],j['location']['name'],j['absolute_url'],(j.get('first_published') or '')[:10],None] for j in get(f'https://boards-api.greenhouse.io/v1/boards/{b}/jobs')['jobs']]
def ash(b): return [[j['title'],j.get('location',''),j['jobUrl'],j.get('publishedAt','')[:10],txt(j.get('descriptionPlain'))] for j in get(f'https://api.ashbyhq.com/posting-api/job-board/{b}')['jobs']]
def lev(b): return [[j['text'],j['categories'].get('location',''),j['hostedUrl'],day(j['createdAt']/1000),txt((j.get('descriptionPlain') or '')+' '+(j.get('additionalPlain') or '')+' '.join(l['content'] for l in j.get('lists',[])))] for j in get(f'https://api.lever.co/v0/postings/{b}?mode=json')]
Q=['research intern','applied scientist','research scientist','machine learning intern','PhD intern','data scientist','research engineer','software engineer intern','hardware intern','product manager intern']
def amz(_):
    o=[]
    E=''.join(f'&normalized_country_code%5B%5D={c}' for c in 'GBR DEU CHE FRA IRL NLD ESP ITA SWE LUX POL ROU CZE'.split())
    A=''.join(f'&normalized_country_code%5B%5D={c}' for c in 'KOR JPN TWN HKG CHN'.split())
    for q,g in [(q,'') for q in Q]+[(q,E) for q in('intern','applied scientist','research','machine learning')]+[(q,A) for q in('intern','applied scientist','machine learning','software engineer','')]:
        for j in get(f'https://www.amazon.jobs/en/search.json?base_query={quote(q)}&result_limit=100&sort=recent{g}')['jobs']:
            try: d=str(datetime.datetime.strptime(re.sub(' +',' ',j['posted_date']),'%B %d, %Y').date())
            except ValueError: d=''
            o.append([j['title'],j['location'],'https://www.amazon.jobs'+j['job_path'],d,txt(' '.join(j.get(k) or '' for k in('description','basic_qualifications','preferred_qualifications')))])
    return o
def goog(_):
    o=[]
    E=''.join('&location='+quote(c) for c in('United Kingdom','Switzerland','Germany','France','Ireland','Netherlands','Poland','Sweden','Denmark','Spain'))
    A=''.join('&location='+quote(c) for c in('South Korea','Japan','Taiwan','Hong Kong','China'))
    for q,g in [(q,'') for q in Q+['student researcher']]+[(q,E) for q in('intern','student researcher','research','machine learning','software engineer')]+[(q,A) for q in('intern','research','machine learning','software engineer','hardware')]:
        s=raw(f'https://www.google.com/about/careers/applications/jobs/results/?q={quote(q)}{g}'); time.sleep(1)
        for b in re.split(r'(?=<li class="lLd3Je")',s)[1:]:
            t=re.search(r'<h3[^>]*>(.*?)</h3>',b); l=re.search(r'jobs/results/(\d+-[a-z0-9-]+)',b); p=re.findall(r'class="r0wTof[^"]*">(.*?)</span>',b)
            if t and l: o.append([html.unescape(t[1]),'; '.join(html.unescape(x).strip('; ') for x in p),'https://www.google.com/about/careers/applications/jobs/results/'+l[1],'',None])
    return o
def apple(_):
    o=[]
    US='united-states-USA'; EUR='united-kingdom-GBR+germany-DEU+switzerland-CHE+france-FRA+ireland-IRL+netherlands-NLD+spain-ESP+italy-ITA+sweden-SWE+denmark-DNK+poland-POL+czechia-CZE'; EA='south-korea-KOR+japan-JPN+taiwan-TWN+hong-kong-HKG+china-mainland-CHN'
    for q,n,loc in(('team=internships-STDNT-INTRN',2,US),('search=machine%20learning&sort=relevance',4,US),('search=research&sort=relevance',4,US),('search=research%20scientist&sort=relevance',3,US),('search=data%20scientist&sort=relevance',2,US),('search=robotics&sort=relevance',2,US),('team=internships-STDNT-INTRN',2,EUR),('search=machine%20learning&sort=relevance',2,EUR),('search=research&sort=relevance',2,EUR),('search=engineer&sort=relevance',3,EUR),('team=internships-STDNT-INTRN',1,EA),('search=machine%20learning&sort=relevance',1,EA),('search=engineer&sort=relevance',3,EA),('search=',2,'south-korea-KOR')):
        for p in range(1,n+1):
            s=raw(f'https://jobs.apple.com/en-us/search?{q}&location={loc}&page={p}'); time.sleep(1.5)
            m=re.search(r'window\.__staticRouterHydrationData\s*=\s*JSON\.parse\("(.*?)"\);',s,re.S)
            for j in json.loads(json.loads('"'+m[1]+'"'))['loaderData']['search']['searchResults']:
                o.append([j['postingTitle'],'; '.join(', '.join(dict.fromkeys(filter(None,[l.get('name'),(l.get('countryName') or '').replace(' of America','')]))) for l in j['locations']),f"https://jobs.apple.com/en-us/details/{j['positionId']}/{j['transformedPostingTitle']}",(j.get('postDateInGMT') or '')[:10],None])
    return o
AC={w:w.upper() for w in 'ai ml ii iii iv ux ui us it hr phd mba llm gpu cpu soc api pm asic'.split()}; AC.update(phd='PhD',and_='and',coreai='CoreAI',msc='MSc')
def msft(_):
    o=[]
    for l,d in re.findall(r'<loc>([^<]+)</loc>(?:\s*<priority>[^<]*</priority>)?\s*<lastmod>([^<]*)',raw('https://apply.careers.microsoft.com/careers/sitemap.xml')):
        m=re.search(r'/job/\d+-(.+?)-+(united-states|united-kingdom|germany|switzerland|ireland|france|netherlands|poland|spain|italy|sweden|denmark|norway|czech-republic|romania|serbia|greece|portugal|finland|belgium|austria|hungary|estonia|korea|japan|taiwan|hong-kong-sar|hong-kong|china)-(.+?)\?',l)
        if m and m[2]!='united-states': m=re.search(r'/job/\d+-(.+?)-+(united-states)-(.+?)\?',l) or m  # 제목에 나라 이름이 든 미국 공고
        if m:
            w=lambda s:' '.join(AC.get(x,x if x in('and','of','for','the','in','to','with') else x.capitalize()) for x in s.split('-') if x)
            o.append([w(m[1]),w(m[3]).replace('Multiple Locations Multiple Locations','Multiple locations')+', '+w(m[2]).replace('Czech Republic','Czechia').replace('Hong Kong Sar','Hong Kong').replace('Korea','South Korea').replace('US','United States'),html.unescape(l),d[:10],None])
    return o
def naver(_):
    o=[]
    for j in get('https://recruit.navercorp.com/rcrt/loadJobList.do?firstIndex=0&recordCountPerPage=100')['list']:
        t=j['annoSubject']; t+=' (인턴)' if j.get('empTypeCdNm')=='인턴' and not re.search('인턴|intern',t,re.I) else ''; d=j.get('staYmd') or ''
        o.append([t,'South Korea',j['jobDetailLink'],f'{d[:4]}-{d[4:6]}-{d[6:]}' if len(d)==8 else '',None])
    return o
def kakao(_):
    o=[]
    for part in('TECHNOLOGY','DESIGN','BUSINESS_SERVICES'):
        p=1
        while p<=8:
            d=get(f'https://careers.kakao.com/public/api/job-list?skillSet=&part={part}&company=ALL&keyword=&employeeType=&page={p}'); time.sleep(1)
            for j in d['jobList']:
                t=j['jobOfferTitle']; t+=' (인턴)' if j.get('employeeTypeName')=='인턴' and not re.search('인턴|intern',t,re.I) else ''
                o.append([t,(j.get('locationNameEn') or j.get('locationName') or '').strip()+', South Korea' if (j.get('locationNameEn') or j.get('locationName') or '').strip() else 'South Korea',f"https://careers.kakao.com/jobs/{j['realId']}",(j.get('regDate') or '')[:10],txt(' '.join(j.get(k) or '' for k in('introduction','workContentDesc','qualification')))])
            p+=1
            if p>d['totalPage']: break
    return o
def toss(_):
    o=[]
    for j in get('https://api-public.toss.im/api/v3/ipd-eggnog/career/jobs')['success']:
        t=j['title'].strip(); e=next((str(m.get('value') or '') for m in j.get('metadata') or [] if m.get('name')=='Employment_Type'),'')
        o.append([t+(' (인턴)' if '인턴' in e and not re.search('인턴|intern',t,re.I) else ''),j['location']['name'],j['absolute_url'],(j.get('first_published') or j.get('updated_at') or '')[:10],None])
    return o
def line(_):
    o=[]
    for e in get('https://careers.linecorp.com/page-data/jobs/page-data.json')['result']['data']['allStrapiJobs']['edges']:
        j=e['node']; end=(j.get('end_date') or '')[:10]
        if not(j.get('publish') and j.get('is_public')) or end and end<str(td) and not j.get('until_filled'): continue
        t=j.get('title_en') or j['title']; co=' '.join(c['name'] for c in j.get('companies') or [])
        if any('intern' in x['name'].lower() for x in j.get('employment_type') or []) and 'intern' not in t.lower(): t+=' (Intern)'
        l='; '.join(c['name'] for c in j.get('cities') or []) or next((x for x in('Taiwan','Hong Kong','Japan') if x in co),'')
        o.append([t,l,f"https://careers.linecorp.com/jobs/{j['strapiId']}/",(j.get('start_date') or '')[:10],None])
    return o
def pre(co,t): return t if co.replace(' ','').lower() in t.replace(' ','').lower() else f'[{co}] {t}'
def lgc(_):
    o=[]
    for j in get('https://api.careers.lg.com/rmk/job/retrieveJobNoticesList',dict(lnbSearch='',hashTagText='',recDate='POST_START_DATE',order='DESC',careerList=[],companyCodeList=[],desireLocList=[],jobGroupList=[]))['data']['jobNoticeList']:
        t=pre(j['companyName'],j['jobNoticeName'].strip()); t+=' (인턴)' if '인턴' in (j.get('careerTypeName') or '') and not re.search('인턴|intern',t,re.I) else ''
        o.append([t,', '.join(filter(None,[(j.get('workLocationName') or '').strip(),'South Korea'])),f"https://careers.lg.com/apply/detail?id={j['jobNoticeId']}",'',None])
    return o
def lgai(_):
    o=[];p=1
    while p<=5:
        d=get(f'https://www.lgresearch.ai/api/board/rcrt/list?pg={p}&pgSz=50&schLangTp=KR&schExpsYn=Y&schJobtypeCd=&schGroupCd=&schRlmCd=&schFld=career&schTxt=')['data']
        o+=[[j['jbrl'].strip(),'South Korea',f"https://www.lgresearch.ai/careers/view?seq={j['seq']}",(j.get('rgstYmd') or '')[:10],txt(j.get('cont'))] for j in d['list']]
        if p>=(d.get('totalPageSize') or 1): break
        p+=1; time.sleep(1)
    return o
def skc(_):
    # 사이트가 첫 화면에서 받은 세션으로 목록을 요청하는 구조라 같은 순서로 읽는다
    import http.cookiejar as cj; from urllib.parse import urlencode
    p='https://www.skcareers.com/Recruit'; H={'User-Agent':'Mozilla/5.0'}; op=u.build_opener(u.HTTPCookieProcessor(cj.CookieJar())); op.open(u.Request(p,headers=H),timeout=40).read(); time.sleep(1)
    q=urlencode({'sort':2,'searchText':'','corpCode':'','jobRole':0,'recruitType':'','workingType':'','workingRegion':''}).encode(); o=[]
    for j in json.loads(op.open(u.Request(p+'/GetRecruitList',data=q,headers={**H,'Content-Type':'application/x-www-form-urlencoded; charset=UTF-8','X-Requested-With':'XMLHttpRequest','Referer':p}),timeout=40).read())['list']:
        if (j.get('remainDay') or 0)<0: continue
        t=pre(j['corpName'],j['title'].strip()); t+=' (인턴)' if re.search('intern|인턴',j.get('recruitType') or '',re.I) and not re.search('인턴|intern',t,re.I) else ''
        try: d=str(datetime.datetime.strptime(re.sub(r'\(.*','',j['start']),'%B %d, %Y').date())
        except ValueError: d=''
        a=(j.get('workingArea') or '').strip(); o.append([t,('' if re.search('nation',a,re.I) or not a else a+', ')+'South Korea',f"{p}/Detail/{j['noticeID']}",d,None])
    return o
def greet(b):
    # 그리팅 채용 페이지. robots.txt 가 검색(제목·링크) 용도를 허용하고 AI 학습은 금지한다 -> 첫 화면의 제목·링크만 읽는다
    h=f'https://{b}.career.greetinghr.com'
    d=json.loads(re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>',raw(h+'/'),re.S)[1]); O={}
    def walk(x):
        if isinstance(x,dict):
            if x.get('openingId') and x.get('title'): O[x['openingId']]=x
            for v in x.values(): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(d); o=[]
    for i,x in O.items():
        if x.get('deploy') is False or (x.get('dueDate') or '9')[:10]<str(td): continue
        P=(x.get('openingJobPosition') or {}).get('openingJobPositions') or []; t=x['title'].strip()
        if any('INTERN' in str((p.get('jobPositionEmployment') or {}).get('employmentType')) for p in P) and not re.search('인턴|intern',t,re.I): t+=' (인턴)'
        L=list(dict.fromkeys((p.get('workspacePlace') or {}).get('place') or '' for p in P)); L=[l for l in L if l]
        L=list(dict.fromkeys(' '.join(list(dict.fromkeys(re.findall(r'[가-힣]+(?:시|도|구|군)(?= |$)',l)))[:3]) or l if re.search('[가-힣]',l) else l for l in L))
        o.append([t,'; '.join(l if KR.search(l) or AS.search(l) or west('',l) else l+', South Korea' for l in L) or 'South Korea',f'{h}/ko/o/{i}',(x.get('openDate') or '')[:10],None])
    return o
def eight(a):
    h,dom=a;o=[]
    for q in('intern','research','machine learning','engineer'):
        for st in(0,10):
            p=get(f'https://{h}/api/pcsx/search?domain={dom}&query={quote(q)}&location=&start={st}')['data']['positions']; time.sleep(5)
            o+=[[j['name'].lstrip('#'),'; '.join(j.get('locations') or []),f"https://{h}/careers/job/{j['id']}",day(j.get('postedTs')),j['name']] for j in p]
    return o
def nflx(_):
    o=[]
    for q in('intern','research','machine learning','data scientist','software engineer'):
        for st in(0,10,20):
            p=get(f'https://explore.jobs.netflix.net/api/apply/v2/jobs?domain=netflix.com&query={quote(q)}&start={st}&num=10')['positions']; time.sleep(6)
            o+=[[j['name'],'; '.join(j.get('locations') or [j.get('location','')]).replace(',',', '),j['canonicalPositionUrl'],day(int(j.get('t_create') or 0)),None] for j in p]
            if len(p)<10: break
    return o
def getp(url,data,t,o):
    try: return json.loads(raw(url,data,t))
    except Exception:
        if o: raise Part(o)
        raise
def wd(a):
    h,t,s=a;o=[]
    for q,off in [('intern',0),('research intern',0),('research scientist',0)]+([('intern',20),('research scientist',20)] if t=='nvidia' else []):
        p=getp(f'https://{h}/wday/cxs/{t}/{s}/jobs',{'appliedFacets':{},'limit':20,'offset':off,'searchText':q},20,o)['jobPostings']; time.sleep(9)
        for j in p:
            d=j.get('postedOn',''); m=re.search(r'(\d+)(\+?) Day',d)
            d='' if m and m[2] else str(td-datetime.timedelta(int(m[1]) if m else 1 if 'Yesterday' in d else 0)) if m or re.search('Today|Yesterday',d) else ''
            l=j.get('locationsText',''); x=j.get('externalPath','')
            if re.match(r'\d+ Locations',l) and re.search(r'/job/(US|[^/]*('+'|'.join(['California','Washington','New-York','Texas','Massachusetts','San-Jose','Seattle','San-Francisco'])+'))',x): l+=', United States'
            o.append([j.get('title',''),l,f'https://{h}/{s}{x}',d,None])
    return o
S=[(n,gh,b) for n,b in dict(Anthropic='anthropic',Databricks='databricks',**{'Scale AI':'scaleai','Together AI':'togetherai','Jane Street':'janestreet','Hudson River Trading':'wehrtyou','Jump Trading':'jumptrading','Allen Institute':'thealleninstitute','Isomorphic Labs':'isomorphiclabs','Epic Games':'epicgames'},Waymo='waymo',Figure='figureai',Stripe='stripe',Airbnb='airbnb',Pinterest='pinterest',Reddit='reddit',Lyft='lyft',Dropbox='dropbox',Coinbase='coinbase',Roblox='roblox',Discord='discord',Instacart='instacart',Cloudflare='cloudflare',Datadog='datadog',MongoDB='mongodb',Nuro='nuro',Samsara='samsara',SpaceX='spacex',Anduril='andurilindustries',Block='block',Figma='figma',Tenstorrent='tenstorrent',Neuralink='neuralink',Okta='okta',Twitch='twitch',Point72='point72',Duolingo='duolingo').items()]
S+=[(n,ash,b) for n,b in {'OpenAI':'openai','Cohere':'cohere','Perplexity':'perplexity','Snowflake':'snowflake','Notion':'notion','ElevenLabs':'elevenlabs','Physical Intelligence':'physicalintelligence','Runway':'runway'}.items()]
S+=[(n,lev,b) for n,b in {'Palantir':'palantir','Zoox':'zoox','Toyota Research Institute':'tri'}.items()]

S+=[(n,gh,b) for n,b in {'Helsing':'helsing','Celonis':'celonis','Adyen':'adyen','N26':'n26','Deliveroo':'deliveroo','Monzo':'monzo','Graphcore':'graphcore','Contentful':'contentful','SumUp':'sumup','HelloFresh':'hellofresh','GoCardless':'gocardless','IMC Trading':'imc','Flow Traders':'flowtraders','Qube Research & Technologies':'quberesearchandtechnologies','XTX Markets':'xtxmarketstechnologies','Intercom':'intercom'}.items()]
S+=[(n,ash,b) for n,b in {'Wayve':'wayve','Synthesia':'synthesia','DeepL':'deepl','Poolside':'poolside','Black Forest Labs':'black-forest-labs','Lovable':'lovable','Photoroom':'photoroom','Legora':'legora','Parloa':'parloa','n8n':'n8n','Multiverse':'multiverse','Dust':'dust','Causaly':'causaly','H Company':'hcompany'}.items()]
S+=[(n,lev,b) for n,b in {'Contentsquare':'contentsquare','Zopa':'zopa'}.items()]
S+=[(n,gh,b) for n,b in {'Coupang':'coupang','KRAFTON':'krafton','Moloco':'moloco','Sendbird':'sendbird','Karrot (Daangn)':'daangn','FuriosaAI':'furiosaai','PayPay':'paypay','Appier':'appier','OKX':'okx','Binance':'binance','Riot Games':'riotgames','Squarepoint':'squarepointcapital'}.items()]
S+=[(n,ash,b) for n,b in {'Twelve Labs':'twelve-labs','Genspark':'genspark','Airwallex':'airwallex'}.items()]
S+=[(n,lev,b) for n,b in {'Woven by Toyota':'woven-by-toyota','Match Group':'matchgroup'}.items()]
S+=[(n,gh,b) for n,b in {'Samsung Research America':'samsungresearchamerica','Samsung Semiconductor':'samsungsemiconductor','Samsung Next':'samsungnext','LG Electronics (US)':'lgelectronics','Motional (Hyundai)':'motional'}.items()]
S+=[('42dot (Hyundai)',ash,'42dot'),('LG AI Research',lgai,0),('LG Group',lgc,0),('SK Group',skc,0)]
S+=[('Naver',naver,0),('Kakao',kakao,0),('Toss',toss,0),('LINE',line,0)]
S=[(n,ghx if n in('SpaceX','Anduril') else f,b) for n,f,b in S]
S+=[('Amazon',amz,0),('Google',goog,0),('Apple',apple,0),('Microsoft',msft,0),]
# 그리팅을 쓰는 국내 회사: 같은 서비스라 한 줄로 천천히
GR=[(n,greet,b) for n,b in {'Upstage':'upstage','Rebellions':'rebellions','Nota AI':'notaai','DEEPNOID':'deepnoid','Wrtn':'wrtn','Musinsa':'musinsa','Kurly':'kurly','Zigbang':'zigbang','MyRealTrip':'myrealtrip','Lemonbase':'lemonbase','Healing Paper':'healingpaper','Finda':'finda','MakinaRocks':'makinarocks','DEEPX':'deepx','Neubility':'neubility','Syntekabio':'syntekabio','RideFlux':'rideflux','StradVision':'stradvision','Scatter Lab':'scatterlab','Bagelcode':'bagelcode','Crowdworks':'crowdworks','BHSN':'bhsn','Allganize':'allganize','ENERZAi':'enerzai','HyperAccel':'hyperaccel','XCENA':'xcena','MangoBoost':'mangoboost','Gaonchips':'gaonchips','WIRobotics':'wirobotics','HYBE':'hybe','AIRS Medical':'airsmed','Proteina':'proteina','Lambda256':'lambda256','Buzzvil':'buzzvil','Dable':'dable','IGAWorks':'igaworks','Kmong':'kmong','Soomgo':'soomgo','Goodoc':'goodoc','Hancom':'hancom','S2W':'s2w','Theori':'theori','ENKI':'enki','Teamsparta':'teamsparta'}.items()]
# Eightfold 도 한도를 공유하므로 한 줄로
E8=[('Netflix',nflx,0),('Qualcomm',eight,('careers.qualcomm.com','qualcomm.com'))]
# Workday 는 회사들이 요청 한도를 공유하므로 한 줄로 천천히
W=[('NVIDIA',wd,('nvidia.wd5.myworkdayjobs.com','nvidia','NVIDIAExternalCareerSite')),('Salesforce',wd,('salesforce.wd12.myworkdayjobs.com','salesforce','External_Career_Site')),('Adobe',wd,('adobe.wd5.myworkdayjobs.com','adobe','external_experienced')),('Intel',wd,('intel.wd1.myworkdayjobs.com','intel','External')),('Samsung (overseas)',wd,('sec.wd3.myworkdayjobs.com','sec','Samsung_Careers'))]
class Part(Exception): pass  # 일부만 읽고 막힌 경우
def run(x):
    try: r=x[1](x[2]); return x[0],r,'' if r else 'empty'
    except Part as e: return x[0],e.args[0],'partial'
    except Exception as e: return x[0],[],repr(e)[:80]
def runw(W,z=20):
    o=[]
    for x in W: o.append(run(x)); time.sleep(z)
    return o
C=[('research',r'research(er)? (scien|eng|intern|staff|fellow|resid|lead)|applied (scien|research)|\bresearcher\b|scientist|student researcher|research'),
('ml',r'machine learning|\bML\b|\bAI\b|deep learning|perception|computer vision|\bNLP\b|\bLLM'),
('data',r'\bdata\b|analytics|analyst'),('quant',r'\bquant(s|itative)?\b|trader|trading'),
('robot',r'robot|autonomy|controls?\b|mechatron|hardware|electrical|mechanical|firmware|silicon|asic|fpga|\bchip|circuit|embedded|avionics|propulsion|manufactur'),
('security',r'security|privacy|cyber'),('design',r'designer|product design|visual design|\bUX\b|\bUI\b'),('product',r'(product|program|project) manag|\bTPM\b|product (operations|lead|owner)'),
('swe',r'software|engineer|developer|\bSRE\b|infrastructure|full.?stack|front.?end|back.?end|architect'),('biz',r'.')]
X=dict(research=r'연구원|연구 ?개발|리서처|리서치|研究|リサーチ|科学家',ml=r'MLOps|(AI|ML)(?=[ /]?[가-힣ァ-ヶ一-龯])|머신 ?러닝|딥 ?러닝|인공지능|機械学習|机器学习|算法|人工智能|大模型',data=r'데이터(?! ?센터)|データ(?!センター)|数据(?!中心)|數據',quant=r'퀀트|量化',robot=r'로봇|하드웨어|반도체|회로|펌웨어|硬件|硬體|ロボ|ハードウェア',security=r'보안|セキュリティ|信息安全',design=r'디자인|디자이너|デザイ|设计师|設計師',product=r'기획|프로덕트 ?(매니저|오너)|\bP[MO]\b|プロダクトマネ|产品经理|產品經理',swe=r'개발|엔지니어|プログラマ|エンジニア|工程[师師]|开发')
C=[(a,b+('|'+X[a] if a in X else '')) for a,b in C]
C=[(a,re.compile(b,re.I)) for a,b in C]
BZ=re.compile(r'영업|세일즈|마케팅|마케터|인사(?!이트)|채용|회계|재무|법무|총무|상담|사업 ?개발|営業|マーケティング|採用|销售|市场营销')
def cat(t):
    if BZ.search(t): return 'biz'
    if re.search(r'data scien',t,re.I): return 'data'
    if re.search(r'\bquant(s|itative)?\b',t,re.I): return 'quant'
    if re.search(r'\bUX\b|user (experience )?research|design research(?! (engineer|scientist))',t,re.I): return 'design'
    if re.search(r'market research|security research|recruit|account exec|sales',t,re.I): return 'security' if 'ecurity res' in t else 'biz'
    for a,r in C:
        if r.search(t): return a
IN=re.compile(r'\b(interns?|internships?|co-?op|student researcher|student program|summer 20\d\d|working student|werkstudent\w*|praktik\w+|stagiaire|(industrial|year) placement|master.?s? thesis)\b|_intern\b|인턴|インターン|实习|實習',re.I); FE=re.compile(r'\b(fellows?|fellowship|residen(t|cy)|visiting researcher)\b',re.I)
SR=re.compile(r'\b(senior|sr\.?|staff|principal|director|manager|lead|head|vp|vice president|distinguished|chief|partner|leader|leadership)\b|시니어|팀장|리더|리드|수석|책임|실장|본부장|高级|资深|シニア|マネージャー',re.I)
ST='AL|AK|AZ|AR|CA|CO|CT|DE|FL|GA|HI|ID|IL|IN|IA|KS|KY|LA|ME|MD|MA|MI|MN|MS|MO|MT|NE|NV|NH|NJ|NM|NY|NC|ND|OH|OK|OR|PA|RI|SC|SD|TN|TX|UT|VT|VA|WA|WV|WI|WY|DC'
USL=re.compile(r'United States|\bUSA?\b|U\.S\.|\b('+ST+r')\b|San Francisco|New York|\bNYC\b|Seattle|Mountain View|Palo Alto|California|Washington|Texas|Boston|Bellevue|Austin|Chicago|Los Altos|Foster City|Pittsburgh|Santa Clara|Sunnyvale|San Jose|San Mateo|Massachusetts|Colorado|Atlanta|Denver|Los Angeles|Hawthorne|Starbase')
NO=re.compile(r'\bCanada\b|, (ON|BC|QC)\b|India|Israel|Australia')

EC=set('GB UK DE FR IE ES IT NL LU SE PL CH AT BE DK FI NO PT CZ RO GR EE HU LT LV SK SI BG HR RS IS'.split())
CN=re.compile(r'United Kingdom|\bUK\b|England|Scotland|Germany|Deutschland|France|Switzerland|Netherlands|Ireland|Spain|Italy|Sweden|Poland|Austria|Belgium|Denmark|Finland|Norway|Portugal|Czech|Romania|Greece|Estonia|Hungary|Lithuania|Latvia|Slovakia|Slovenia|Bulgaria|Croatia|Serbia|Luxembourg|Iceland|Europe\b|\bEMEA\b|\bEU\b')
CT=re.compile(r'\b(London|Edinburgh|Bristol|Oxford|Munich|München|Hamburg|Frankfurt|Cologne|Köln|Stuttgart|Tübingen|Freiburg|Heidelberg|Dresden|Leipzig|Aachen|Karlsruhe|Zurich|Zürich|Geneva|Lausanne|Basel|Amsterdam|Eindhoven|Rotterdam|Utrecht|Stockholm|Gothenburg|Copenhagen|Oslo|Helsinki|Warsaw|Krak[oó]w|Wroc[lł]aw|Prague|Vienna|Budapest|Bucharest|Belgrade|Madrid|Barcelona|Lisbon|Porto|Milan|Rome|Brussels|Luxembourg|Tallinn|Vilnius|Riga|Grenoble|Lyon|Toulouse|Nice)\b')
CA=re.compile(r'\b(Paris|Berlin|Dublin|Athens|Manchester|Birmingham)\b')
KR=re.compile(r'Korea|Seoul|Pangyo|Bundang|Seongnam|Gwacheon|Suwon|Busan|Daejeon|Incheon|\bKR\b|서울|판교|성남|분당|경기|대전|부산|대한민국',re.I)
AS=re.compile(r'Japan|Tokyo|Osaka|Kyoto|Yokohama|Nagoya|Fukuoka|Taiwan|Taipei|Hsinchu|Taichung|Tainan|Hong ?Kong|China\b|Beijing|Shanghai|Shenzhen|Guangzhou|Hangzhou|Suzhou|Chengdu|Nanjing|Dalian|Xiamen|Macau|\b(JP|TW|HK|CN)\b|東京|大阪|京都|福岡|日本|台北|新竹|香港|北京|上海|深圳',re.I)
HOME={'PayPay':'A','Naver':'K','Kakao':'K','Toss':'K','Karrot (Daangn)':'K','KRAFTON':'K'}  # 위치가 "Hybrid"처럼만 적힌 경우
def region(n,p):
    """한 위치 표기 -> U(미국) E(유럽) K(한국) A(그 밖의 동아시아) 조합 또는 '' """
    if n in('Amazon','NVIDIA'):
        m=re.match(r'([A-Z]{2}), ',p)
        if m: return 'K' if m[1]=='KR' else 'A' if m[1] in('JP','TW','HK','CN') else west(n,p)
    a=('K' if KR.search(p) else '')+('A' if AS.search(p) else '')
    w=west(n,p)
    return w+a or ('' if not re.fullmatch(r'(?i)\s*(hybrid|remote|on.?site|full remote)?\s*',p) else HOME.get(n,''))
def west(n,p):
    if n in('Amazon','NVIDIA'):
        m=re.match(r'([A-Z]{2}), ',p)
        if m: return 'U' if m[1]=='US' else 'E' if m[1] in EC else ''
    if re.match(r'US-[A-Z]{2}\b',p): return 'U'
    if NO.search(p) and not re.search(r'\bUSA?\b|United States|United Kingdom|\bUK\b',p): return ''
    st=re.search(r',\s*('+ST.replace('DE|','')+r')\b',p); c=CN.search(p)
    e=bool(c or (not st and (CT.search(p) or CA.search(p))))
    return ('U' if USL.search(re.sub(r'\bDE\b','',p) if e else p) else '')+('E' if e else '')
def rows(n,js):
    R={}
    for t,l,x,d,body in js:
        P=[(p.strip(),region(n,p.strip())) for p in dict.fromkeys(re.split(r'[;|•]',l or ''))]; P=[p for p in P if p[1]]
        if not P: continue
        a=''.join(k for k in 'UEKA' if any(k in p[1] for p in P))
        ty='intern' if IN.search(t) else 'fellow' if FE.search(t) else 'full'; c=cat(t); df=n in('SpaceX','Anduril') and 'U' in a
        if ty=='full' and (c=='biz' or n in('SpaceX','Anduril') or re.search('technician|welder|machinist|assembler|operator|inspector|인재 ?풀|기사\b|技术员',t,re.I)): continue
        v=['us','All 6 postings sampled from this company mention US citizenship or permanent residency requirements. Check the original posting.'] if df else ['us',t] if re.search('citizenship required',t,re.I) else ['unk',''] if body is None else tag(body) or ['none','']
        L=[p for p,_ in P]
        if n in('Apple','Microsoft','Netflix','Qualcomm'): L=[re.sub(', United States( of America)?$','',p) or 'United States' for p in L]
        L=list(dict.fromkeys(L))
        R[x]=dict(c=n,t=t.strip(),l='; '.join(L[:3])+(f' +{len(L)-3} more' if len(L)>3 else ''),u=x,d=d,k=c,y=ty,s=int(ty=='full' and bool(SR.search(t))),v=v[0],w=v[1],a=a)
    return R
def load(p,d):
    try: return json.load(open(p,encoding='utf8'))
    except FileNotFoundError: return d
W=W[td.toordinal()%len(W):]+W[:td.toordinal()%len(W)]  # 날마다 다른 회사부터
def meta(st):
    M=st.setdefault('meta',{})
    for x in load('meta_found.json',[]):
        m=re.fullmatch(r'https://www\.metacareers\.com/(?:profile/)?(?:jobs|job_details)/(\d+)/?(?:\?.*)?',str(x[1]))
        if m and x[0]: k=f'https://www.metacareers.com/profile/job_details/{m[1]}/'; M[k]={'t':str(x[0])[:160],'l':str(x[2] if len(x)>2 else '')[:80] or M.get(k,{}).get('l',''),'seen':str(td)}
    if os.path.exists('meta_found.json'): os.replace('meta_found.json','meta_found.done.json')
    for k in [k for k,v in M.items() if (td-datetime.date.fromisoformat(v['seen'])).days>30]: del M[k]
    R={}
    for k,v in M.items():
        t=v['t']; ty='intern' if IN.search(t) else 'fellow' if FE.search(t) else 'full'
        R[k]=dict(c='Meta',t=t,l=v['l'] or 'Location: see posting',u=k,d='',k=cat(t),y=ty,s=int(ty=='full' and bool(SR.search(t))),v='unk',w='',g=1,a=region('Meta',v['l']) or '?')
    return R
def main():
    old=load('site/jobs.json',[]); st=load('state.json',{'ok':{},'first':{}}); by=collections.defaultdict(dict)
    for r in old:
        r['l']=re.sub(r' 외 (\d+)곳',r' +\1 more',r['l']).replace('여러 곳','Multiple locations'); r.setdefault('a','U')
        by[r['c']][r['u']]=r
    first_eu=not st.get('eu'); st['eu']=1; first_ea=not st.get('ea'); st['ea']=1
    base=not st['first']
    if base: st['first']={r['u']:'' for r in old}
    with T(14) as p:
        w=p.submit(runw,W); e8=p.submit(runw,E8); g=p.submit(runw,GR,1); res=list(p.map(run,S))+g.result()+w.result()+e8.result()
    A={};stale={};fail={}
    mt=meta(st)
    if mt:
        A['Meta']=mt
        for x in mt: st['first'].setdefault(x,str(td) if 'Meta' in by else '')
    for n,js,e in res:
        if not e: A[n]=rows(n,js); known=n in st['ok'] or n in by; st['ok'][n]=str(td)
        else:
            fail[n]=e; last=st['ok'].get(n) or ('2026-12-30' if by.get(n) else '')
            if by.get(n) and last and (td-datetime.date.fromisoformat(last)).days<=14: A[n]=dict(by[n]); stale[n]=last; st['ok'][n]=last
            if js: A[n]={**A.get(n,{}),**rows(n,js)}; stale.setdefault(n,str(td)); st['ok'].setdefault(n,str(td))
            known=n in by
            if n not in A: continue
        for x in A[n]: st['first'].setdefault(x,str(td) if known and not (first_eu and 'E' in A[n][x]['a']) and not (first_ea and re.search('[KA]',A[n][x]['a'])) else '')
    R=[r for v in A.values() for r in v.values()]
    if old and len(R)<len(old)*.6: print(json.dumps({'error':'too few rows, nothing written','rows':len(R),'before':len(old),'failed':fail},ensure_ascii=False)); sys.exit(1)
    for r in R: r['f']=st['first'].get(r['u'],'')
    st['first']={r['u']:r['f'] for r in R}
    R.sort(key=lambda r:(r['d'] or r['f'],r['u']),reverse=True)
    miss=[n for n in fail if n not in A]
    # 지난 갱신과 비교해 열린 수와 닫힌 수. 이번에 처음 넣은 회사와 못 읽은 회사는 세지 않는다
    now={r['u'] for r in R}; was={r['u'] for r in old}; same=lambda r: r['c'] in by and r['c'] not in fail and r['c']!='Meta'
    opened=sum(r['u'] not in was and same(r) for r in R); closed=sum(r['u'] not in now and same(r) for r in old)
    for p,s in(('site/jobs.json','[\n'+',\n'.join(json.dumps(r,ensure_ascii=False,separators=(',',':')) for r in R)+'\n]'),('site/meta.json',json.dumps({'date':str(td),'opened':opened,'closed':closed,'stale':stale,'missing':miss},ensure_ascii=False)),('state.json',json.dumps(st,ensure_ascii=False))):
        open(p+'.tmp','w',encoding='utf8').write(s); os.replace(p+'.tmp',p)
    new=[r for r in R if r['f']==str(td)]; cc=collections.Counter
    print('counts',dict(cc(r['c'] for r in R)))
    print(json.dumps({'date':str(td),'rows':len(R),'companies':len(A),'opened':opened,'closed':closed,'new':len(new),'new_interns':[f"{r['c']}: {r['t']} {r['u']}" for r in new if r['y']!='full' and not r['v'] in('no','us')][:15],'failed':fail,'stale':stale,'missing':miss},ensure_ascii=False))
if __name__=='__main__': main()
