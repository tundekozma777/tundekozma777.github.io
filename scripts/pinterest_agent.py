"""YourNextRole Pinterest publisher. Secrets are only read in a trusted Actions run.
Queue entries are permanent single-use reservations: never edit/delete/retry them.
A normal deployment or manual workflow run can only audit; only a new queue file
added to main on its first push attempt can schedule one post.
"""
import datetime as dt
import hashlib
import html
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TZ = ZoneInfo("Europe/Athens")
ORIGIN = "https://www.tundekozma.com"
RAW = "https://raw.githubusercontent.com/tundekozma777/tundekozma777.github.io"
QUEUE = ROOT / "pinterest/queue"
SLOTS = {9, 12, 15, 19, 22}
DAILY_CAP = len(SLOTS)
LEGACY_IDS = {"9461932b-7cfe-41c8-b7db-4d0b0d599187"}
LEGACY_TITLES = ["Medical Coder (CCS / CIC)", "Remote Business Analyst, Excel and Forecasting", "FP&A Analyst"]
UUID = re.compile(r"[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12}")
SLOT = re.compile(r"\d{4}-\d{2}-\d{2}-(?:" + "|".join(f"{h:02d}" for h in sorted(SLOTS)) + r")\.json")
BANNED = re.compile(r"micro1|referral|commission", re.I)
BLOG_SLUG = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
BLOG_START = dt.date(2027,1,2)
BLOG_REPEAT_DAYS = 6
BOARDS = {
    "career-blog": ("Career Blog & Advice", r"\b(career blog|career advice|career tips|interview tips)\b"),
    "ai-training-jobs": ("AI Training & Data Jobs", r"\b(ai|data|machine learning)\b"),
    "software-engineering-jobs": ("Software Engineering Jobs", r"\b(software|programming|developer|cybersecurity)\b"),
    "engineering-jobs": ("Engineering & Robotics Jobs", r"\b(engineering|robotics|cad|mechanical)\b"),
    "healthcare-jobs": ("Remote Healthcare & Medical Jobs", r"\b(healthcare|medical|medicine|clinical|nursing)\b"),
    "language-audio-jobs": ("Language & Audio Jobs", r"\b(language|transcription|translation|audio)\b"),
    "business-finance-jobs": ("Business & Finance Jobs", r"\b(business|finance|accounting|analytics)\b"),
    "legal-jobs": ("Legal & Law Jobs", r"\b(legal|law|attorney)\b"),
    "education-research-jobs": ("Science & Education Jobs", r"\b(science|research|education|mathematics)\b"),
    "creative-jobs": ("Arts & Design Jobs", r"\b(art|arts|design|creative)\b"),
    "other-specialist-jobs": ("Specialist Career Opportunities", r"\b(specialist career|specialist opportunities)\b"),
}
POST = """id status externalLink text dueAt sentAt createdAt metadata { ... on PinterestPostMetadata { url title board { serviceId } } }"""
ORG = "query Organizations { account { organizations { id } } }"
CHANNELS = """query Connected($org: OrganizationId!) { channels(input: {organizationId: $org}) { id service name displayName externalLink isDisconnected isLocked } }"""
BOARDS_Q = """query ReadBoards($cid: ChannelId!) { channel(input: {id: $cid}) { metadata { ... on PinterestMetadata { boards { serviceId name } } } } }"""
POSTS = """query AllPins($input: PostsInput!, $after: String) { posts(input: $input, first: 100, after: $after) { edges { node { """ + POST + """ } } pageInfo { endCursor hasNextPage } } }"""
LOOKUP = "query ReadPin($input: PostInput!) { post(input: $input) { " + POST + " } }"
CREATE = """mutation NewPin($input: CreatePostInput!) { createPost(input: $input) { __typename ... on PostActionSuccess { post { """ + POST + """ } } } }"""
EDIT = """mutation EditPin($input: EditPostInput!) { editPost(input: $input) { __typename ... on PostActionSuccess { post { """ + POST + """ } } } }"""
DELETE = """mutation DeleteTestDraft($input: DeletePostInput!) { deletePost(input: $input) { __typename ... on DeletePostSuccess { id } } }"""
BOARD_CREATE = """mutation NewBoard($input: CreatePinterestBoardInput!) { createPinterestBoard(input: $input) { __typename ... on CreatePinterestBoardSuccess { board { name serviceId } } } }"""

class Blocked(Exception):
    pass

def require(condition, reason):
    if not condition:
        raise Blocked(reason)

def normalized(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).casefold()).strip()

def instant(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00"))

def listed_by(job, day):
    """The owner prefers yesterday, then today, then older active listings.
    An older listing is eligible only with the same fresh verification as any other."""
    stamp = job.get("added_at") or job.get("posted_at")
    try:
        return dt.date.fromisoformat(stamp[:10]) <= day
    except (TypeError, ValueError):
        return False

def slot_due(path, job_id):
    due=dt.datetime.strptime(path.stem,"%Y-%m-%d-%H").replace(tzinfo=TZ)
    # Owner explicitly approved this one missed slot, on December 28 only.
    if path.name=="2026-12-28-15.json" and job_id=="36e76ca9-8c78-4508-ad3a-817e9a12dfea":
        return due.replace(minute=20)
    # Owner explicitly approved both Dec 29 catch-ups at 15:23 Athens.
    if path.name=="2026-12-29-12.json" and job_id=="522b2d9c-c511-4e01-a15a-862a055620f8":
        return due.replace(hour=15,minute=55)
    if path.name=="2026-12-29-15.json" and job_id=="ffd98004-ff80-4c36-9cf5-0b225fb46f2b":
        return due.replace(hour=16,minute=15)
    # Explicit owner approval on Jan 1 at 11:58 Athens for one different job.
    if path.name=="2027-01-01-12.json" and job_id=="56f60576-cc05-4348-8a6c-58b7f2b3f995":
        return due.replace(minute=15)
    return due

def same_job(title, other):
    a, b = normalized(title), normalized(other)
    return bool(a and b and (a == b or f" {a} " in f" {b} " or (len(b) > 16 and f" {b} " in f" {a} ")))

def duplicate(title, posts):
    for p in posts:
        m = p.get("metadata") or {}
        if same_job(title, m.get("title") or "") or same_job(title, p.get("text") or ""):
            return True
    return False

def duplicate_candidate_ids(jobs, posts):
    """Expose only public feed UUIDs that would fail the existing duplicate
    guard. Never output private Buffer post text, metadata or credentials."""
    return sorted({j["id"] for j in jobs
                   if isinstance(j, dict) and isinstance(j.get("id"), str)
                   and UUID.fullmatch(j["id"]) and isinstance(j.get("title"), str)
                   and duplicate(j["title"], [p for p in posts if not is_blog_destination((p.get("metadata") or {}).get("url"))])})

def report_candidate_duplicates(jobs, posts):
    print("PREFLIGHT_DUPLICATE_JOB_IDS "+json.dumps(duplicate_candidate_ids(jobs,posts)),flush=True)

def day_posts(posts, day):
    ids = set()
    for p in posts:
        if p.get("status") not in {"sent", "sending", "scheduled", "error"}:
            continue
        stamps = [p.get("sentAt"), p.get("dueAt")]
        if not any(stamps):
            stamps = [p.get("createdAt")]
        if any(s and instant(s).astimezone(TZ).date() == day for s in stamps):
            ids.add(p["id"])
    return ids

class Buffer:
    def __init__(self, key):
        require(bool(key), "MISSING_BUFFER_KEY")
        self.key = key
        self.free_remaining = None
    def call(self, doc, **variables):
        require(doc in {ORG, CHANNELS, BOARDS_Q, POSTS, LOOKUP, CREATE, EDIT, BOARD_CREATE, DELETE}, "UNKNOWN_OPERATION")
        require(self.free_remaining is None or self.free_remaining>0,"BUFFER_FREE_QUOTA_EXHAUSTED")
        ctx = http.client.HTTPSConnection("api.buffer.com", timeout=18)
        try:
            ctx.request("POST", "/", json.dumps({"query":doc,"variables":variables}),
                        {"Authorization":"Bearer "+self.key,"Content-Type":"application/json","Accept":"application/json"})
            res = ctx.getresponse()
            require(res.status == 200, "BUFFER_HTTP_"+str(res.status))
            # Parse only numeric counters; never emit headers, keys or credit links.
            limits = {}
            for name in ("15m","24h","30d"):
                status = re.search(r'"'+name+r'"\s*;([^,]+)',res.getheader("RateLimit",""))
                policy = re.search(r'"'+name+r'"\s*;([^,]+)',res.getheader("RateLimit-Policy",""))
                if status and policy:
                    r = re.search(r'\br=(\d+)',status.group(1))
                    t = re.search(r'\bt=(\d+)',status.group(1))
                    q = re.search(r'\bq=(\d+)',policy.group(1))
                    if r and t and q:
                        limits[name]=(int(q.group(1)),int(r.group(1)),int(t.group(1)))
            credits_header=res.getheader("Buffer-RateLimit-Credits","0")
            credits=int(credits_header) if re.fullmatch(r"-?\d+",credits_header) else 0
            if len(limits)==3:
                self.free_remaining=min(v[1]-(max(0,credits) if k!="15m" else 0) for k,v in limits.items())
                if doc==ORG:
                    q,r,t=limits["30d"]
                    print(f"BUFFER_30D q={q} r={r} t={t}",flush=True)
            body = json.loads(res.read(3_000_000))
        finally:
            ctx.close()
        if body.get("errors"):
            # Never log messages, IDs, response bodies, content or authentication.
            raise Blocked("BUFFER_GRAPHQL_"+("VALIDATION_FAILED" if any((e.get("extensions") or {}).get("code") == "GRAPHQL_VALIDATION_FAILED" for e in body["errors"]) else "QUERY_FAILED"))
        require(isinstance(body.get("data"), dict), "BUFFER_MISSING_DATA")
        return body["data"]
    def channel(self):
        hits = {}
        for org in self.call(ORG)["account"]["organizations"]:
            for ch in self.call(CHANNELS, org=org["id"])["channels"]:
                names = [ch.get("name"),ch.get("displayName"),urlsplit(ch.get("externalLink") or "").path.strip("/").split("/")[0]]
                if ch["service"].lower()=="pinterest" and any(re.sub("[^a-z0-9]","",(n or "").lower()) in {"ynextrole","yournextrole"} for n in names):
                    hits[ch["id"]] = (org["id"], ch)
        require(len(hits)==1,"PINTEREST_PROFILE_NOT_UNIQUE")
        cid, (org, ch) = next(iter(hits.items()))
        require(not ch["isDisconnected"] and not ch["isLocked"],"PINTEREST_DISCONNECTED")
        return cid, org
    def boards(self,cid):
        rows=self.call(BOARDS_Q,cid=cid)["channel"]["metadata"]["boards"]
        require(all(r["serviceId"] and r["name"] for r in rows),"BOARD_RESPONSE_INVALID")
        return {r["serviceId"]:r["name"] for r in rows}
    def posts(self,cid,org):
        params={"organizationId":org,"filter":{"channelIds":[cid],"status":["draft","error","needs_approval","scheduled","sending","sent"]}}
        result, seen, cursor = [], set(), None
        for _ in range(100):
            page=self.call(POSTS,input=params,after=cursor)["posts"]
            for edge in page["edges"]:
                p=edge["node"]
                if p["id"] not in seen:
                    seen.add(p["id"]); result.append(p)
            if not page["pageInfo"]["hasNextPage"]:
                return result
            new=page["pageInfo"]["endCursor"]
            require(new and new!=cursor,"POST_PAGINATION_STUCK")
            cursor=new
        raise Blocked("POST_HISTORY_INCOMPLETE")
    def post(self,pid):
        return self.call(LOOKUP,input={"id":pid})["post"]

def public_get(url, limit):
    req=urllib.request.Request(url,headers={"User-Agent":"YourNextRole-Pinterest/1.0"})
    # Only idempotent public-file reads may retry; no Buffer mutation is retried.
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req,timeout=20) as r:
                require(urlsplit(r.geturl()).hostname==urlsplit(url).hostname,"UNEXPECTED_PUBLIC_REDIRECT")
                data=r.read(limit+1)
                require(len(data)<=limit,"PUBLIC_FILE_TOO_LARGE")
                return data
        except urllib.error.HTTPError as e:
            transient=e.code in {500,502,503,504} or (e.code==404 and urlsplit(url).hostname=="raw.githubusercontent.com")
            if not transient or attempt==2:
                raise Blocked("PUBLIC_HTTP_"+str(e.code))
        except (urllib.error.URLError,TimeoutError):
            if attempt==2:
                raise Blocked("PUBLIC_READ_UNAVAILABLE")
        time.sleep(2**attempt)

def choose_board(rows, category):
    name, pat=BOARDS[category]
    exact=[k for k,v in rows.items() if normalized(v)==normalized(name)]
    if not exact:
        exact=[k for k,v in rows.items() if normalized(v)==normalized("Remote "+name)]
    if len(exact)==1:
        return exact[0]
    matches=[k for k,v in rows.items() if re.search(pat,normalized(v),re.I)]
    if len(matches)==1:
        return matches[0]
    if len(matches)>1 or len(exact)>1:
        raise Blocked("BOARD_MATCH_AMBIGUOUS")
    return None

def board_id(api,cid,cat):
    rows=api.boards(cid)
    bid=choose_board(rows,cat)
    if bid:
        return bid
    board_api=Buffer(os.environ.get("BUFFER_BOARD_KEY",""))
    bc,_=board_api.channel()
    require(bc==cid,"BOARD_ACCOUNT_MISMATCH")
    rows=board_api.boards(cid)
    bid=choose_board(rows,cat)
    if bid:
        return bid
    name=BOARDS[cat][0]
    # Explicitly approved by the owner; never retry an uncertain create.
    reply=board_api.call(BOARD_CREATE,input={"channelId":cid,"name":name,
        "description":("Career advice, interview preparation and remote-work guides from YourNextRole." if cat=="career-blog" else "Explore recently listed career opportunities. Check pay, location requirements and application details on YourNextRole.")})["createPinterestBoard"]
    require(reply["__typename"]=="CreatePinterestBoardSuccess","BOARD_CREATE_NOT_CONFIRMED")
    bid=reply["board"]["serviceId"]
    require(api.boards(cid).get(bid)==name,"BOARD_NOT_VERIFIED")
    print("BOARD_CREATED_VERIFIED")
    return bid

def is_blog(m):
    return m.get("kind") == "blog"

def entry_id(m):
    return "blog:"+m["blog_slug"] if is_blog(m) else m["job_id"]

def blog_url(slug):
    require(isinstance(slug,str) and BLOG_SLUG.fullmatch(slug) and len(slug)<=100,"BLOG_SLUG_INVALID")
    return ORIGIN+"/blog/"+slug+"/"

def is_blog_destination(url):
    u=urlsplit(url or "")
    return u.hostname in {"www.tundekozma.com","tundekozma.com","yournextrole.us","www.yournextrole.us"} and bool(re.fullmatch(r"/blog/[a-z0-9]+(?:-[a-z0-9]+)*/?",u.path))

def blog_duplicate(m, posts, day):
    path=urlsplit(blog_url(m["blog_slug"])).path.rstrip("/")
    for p in posts:
        md=p.get("metadata") or {}
        u=md.get("url") or ""
        if not is_blog_destination(u) or urlsplit(u).path.rstrip("/")!=path:
            continue
        if normalized(md.get("title",""))==normalized(m["title"]) or normalized(p.get("text",""))==normalized(m["description"]):
            return True
        stamp=p.get("sentAt") or p.get("dueAt")
        if p.get("status")!="sent" or not stamp or (day-instant(stamp).astimezone(TZ).date()).days<BLOG_REPEAT_DAYS:
            return True
    return False

def post_duplicate(m, posts, day):
    # Blog advice is not a job advertisement; keep the existing job title
    # matching on actual job posts, but never treat a blog as a job duplicate.
    if is_blog(m):
        return blog_duplicate(m,posts,day)
    return duplicate(m["job_title"],[p for p in posts if not is_blog_destination((p.get("metadata") or {}).get("url"))])

def blog_posts_today(posts, day):
    return day_posts([p for p in posts if is_blog_destination((p.get("metadata") or {}).get("url"))],day)

def safe_mix(m, posts, day):
    posted=day_posts(posts,day)
    blogs=blog_posts_today(posts,day)
    return len(posted)<DAILY_CAP and (not blogs if is_blog(m) else len(posted-blogs)<4 if day>=BLOG_START else True)

def validate_blog_manifest(path, now, entries, m):
    require(set(m)=={"kind","blog_slug","blog_title","verified_at","title","description","alt","image_sha256"},"BLOG_MANIFEST_FIELDS_INVALID")
    require(all(isinstance(x,str) and x.strip() for x in m.values()),"EMPTY_MANIFEST_FIELD")
    target=blog_url(m["blog_slug"])
    due=slot_due(path,entry_id(m))
    require(due.date()==now.date() and due.date()>=BLOG_START and dt.timedelta(minutes=4)<=due-now<=dt.timedelta(minutes=50),"SLOT_NOT_CURRENT_OR_TOO_LATE")
    verified=instant(m["verified_at"])
    require(verified.tzinfo is not None and dt.timedelta(0)<=now-verified<=dt.timedelta(minutes=60),"VERIFICATION_STALE")
    require(len({other.name for other,_ in entries if other.name.startswith(due.date().isoformat()+"-")})<=DAILY_CAP,"DAILY_RESERVATIONS_LIMIT")
    for other,data in entries:
        if other.name==path.name or not is_blog(data):
            continue
        prev=dt.date.fromisoformat(other.stem[:10])
        require(prev!=due.date(),"BLOG_ALREADY_RESERVED_TODAY")
        if data.get("blog_slug")==m["blog_slug"]:
            require((due.date()-prev).days>=BLOG_REPEAT_DAYS,"BLOG_RECENTLY_RESERVED")
            require(normalized(data.get("title",""))!=normalized(m["title"]) and normalized(data.get("description",""))!=normalized(m["description"]),"BLOG_COPY_DUPLICATE")
    require(1<=len(m["title"])<=100 and 1<=len(m["description"])<=500 and 1<=len(m["alt"])<=500,"PIN_LENGTH_INVALID")
    require(not BANNED.search(" ".join([m["title"],m["description"],m["alt"]])),"FORBIDDEN_MARKETING_TEXT")
    require(re.fullmatch(r"[a-f0-9]{64}",m["image_sha256"]),"IMAGE_HASH_INVALID")
    return m,due,target,"career-blog"

def verify_blog_page(data, target, title):
    source=data.decode("utf-8")
    headings=re.findall(r"<h1(?:\s[^>]*)?>(.*?)</h1>",source,re.I|re.S)
    h1=[html.unescape(re.sub(r"<[^>]*>","",x)).strip() for x in headings]
    canon=re.findall(r'<link\s+rel=["\']canonical["\']\s+href=["\']([^"\']+)["\']',source,re.I)
    require(len(h1)==1 and h1[0]==title and canon==[target] and re.search(r'"@type"\s*:\s*"BlogPosting"',source),"BLOG_PAGE_NOT_VERIFIED")

def validate_manifest(path, now, jobs, entries):
    require(SLOT.fullmatch(path.name),"INVALID_SLOT_FILE")
    m=json.loads(path.read_text())
    if is_blog(m):
        return validate_blog_manifest(path,now,entries,m)
    require(set(m)=={"job_id","job_title","pay","region","verified_at","title","description","alt","image_sha256"},"MANIFEST_FIELDS_INVALID")
    require(all(isinstance(x,str) and x.strip() for x in m.values()),"EMPTY_MANIFEST_FIELD")
    jid=m["job_id"]
    require(UUID.fullmatch(jid) and jid not in LEGACY_IDS,"INVALID_OR_PREVIOUS_JOB")
    due=slot_due(path,jid)
    require(due.date()==now.date() and int(path.stem[-2:]) in SLOTS and dt.timedelta(minutes=4)<=due-now<=dt.timedelta(minutes=50),"SLOT_NOT_CURRENT_OR_TOO_LATE")
    verified=instant(m["verified_at"])
    require(verified.tzinfo is not None and dt.timedelta(0)<=now-verified<=dt.timedelta(minutes=60),"VERIFICATION_STALE")
    require(not any(same_job(m["job_title"],t) for t in LEGACY_TITLES),"LEGACY_TITLE_DUPLICATE")
    require(all(other.name==path.name or is_blog(other_data) or (other_data["job_id"]!=jid and not same_job(m["job_title"],other_data["job_title"])) for other,other_data in entries),"JOB_ALREADY_RESERVED")
    require(len({other.name for other,_ in entries if other.name.startswith(due.date().isoformat()+"-")})<=DAILY_CAP,"DAILY_RESERVATIONS_LIMIT")
    if due.date()>=BLOG_START:
        require(len({other.name for other,data in entries if other.name.startswith(due.date().isoformat()+"-") and not is_blog(data)})<=4,"DAILY_JOB_RESERVATIONS_LIMIT")
    found=[j for j in jobs if j.get("id")==jid]
    require(len(found)==1,"JOB_NOT_LIVE_ON_PORTAL")
    job=found[0]
    require(listed_by(job,due.date()) and job.get("apply_url") and job.get("title")==m["job_title"] and job.get("pay")==m["pay"],"JOB_CHANGED_OR_DATE_INVALID")
    # Prefer yesterday, then today, then the newest older available job. Inactive/uncertain
    # candidates may be skipped. All accepted entries have a recorded verification.
    require(1<=len(m["title"])<=100 and 1<=len(m["description"])<=500 and 1<=len(m["alt"])<=500,"PIN_LENGTH_INVALID")
    require(not BANNED.search(" ".join([m["title"],m["description"],m["alt"],m["region"]])),"FORBIDDEN_MARKETING_TEXT")
    require(normalized(m["job_title"]) in normalized(m["title"]+" "+m["description"]),"JOB_TITLE_MISSING")
    require(m["pay"] in m["description"],"PAY_NOT_EXACT")
    require(m["region"] in m["description"],"REGION_MISSING")
    require(re.fullmatch(r"[a-f0-9]{64}",m["image_sha256"]),"IMAGE_HASH_INVALID")
    cat=subprocess.check_output(["node","-e","const c=require('./assets/category-map.js'); console.log(c.classify(JSON.parse(process.argv[1])));",json.dumps(job)],cwd=ROOT,text=True).strip()
    require(cat in BOARDS,"CATEGORY_INVALID")
    target=ORIGIN+"/categories/"+cat+"/#jobs"
    return m, due, target, cat

def verify_saved(p, target, bid, title):
    md=p.get("metadata") or {}
    return md.get("url")==target and md.get("title")==title and (md.get("board") or {}).get("serviceId")==bid

def success(response, operation):
    require(response["__typename"]=="PostActionSuccess",operation+"_NOT_CONFIRMED")
    return response["post"]

def audit(api,cid,org):
    print("STAGE_AUDIT_HISTORY",flush=True)
    posts=api.posts(cid,org)
    print("STAGE_AUDIT_BOARDS",flush=True)
    boards=api.boards(cid)
    print("AUDIT_OK boards="+str(len(boards))+" history="+str(len(posts))+" mutations=0")
    previous=[p for p in posts if (p.get("externalLink") or "").rstrip("/").endswith("/pin/238761217742110324")]
    if previous:
        target=(previous[0].get("metadata") or {}).get("url") or ""
        print("PREVIOUS_PIN_DESTINATION="+("OWN_SITE_EXPECTED_CATEGORY" if urlsplit(target).hostname=="www.tundekozma.com" and urlsplit(target).path=="/categories/healthcare-jobs/" else "OWN_SITE" if urlsplit(target).hostname in {"www.tundekozma.com","tundekozma.com","yournextrole.us","www.yournextrole.us"} else "NOT_VERIFIED"))
    else:
        print("PREVIOUS_PIN_NOT_IN_BUFFER_HISTORY")
    audit_history(posts)
    try:
        jobs=json.loads(public_get(ORIGIN+"/data/jobs.json",3_000_000))["jobs"]
        report_candidate_duplicates(jobs,posts)
    except Exception:
        print("PREFLIGHT_DUPLICATES_UNAVAILABLE",flush=True)


def audit_history(posts):
    today=dt.datetime.now(TZ).date()
    print("TODAY_BUFFER_POSTS="+str(len(day_posts(posts,today))))
    # Read-only verification after each scheduled slot, including publication URL
    # and Buffer-recorded outbound destination. The agent additionally checks
    # the public Pin when available.
    recovery=ROOT/"pinterest/recovery/2027-01-01-12.json"
    reservations=list(QUEUE.glob("*.json"))+([recovery] if recovery.is_file() else [])
    for path in sorted(reservations):
        if not SLOT.fullmatch(path.name):
            continue
        slot=dt.datetime.strptime(path.stem,"%Y-%m-%d-%H").replace(tzinfo=TZ)
        if not 0 <= (today-slot.date()).days <= 1:
            continue
        m=json.loads(path.read_text())
        matching=[p for p in posts if (p.get("metadata") or {}).get("title")==m["title"] and p.get("text")==m["description"]]
        if len(matching)!=1:
            print("PIN_AUDIT "+path.stem+" "+entry_id(m)+" status=not_unique_or_missing")
            continue
        p=matching[0]
        dest=(p.get("metadata") or {}).get("url") or ""
        link=p.get("externalLink") or ""
        if not re.fullmatch(r"https://(?:[a-z0-9-]+\.)?pinterest\.com/pin/[0-9]+/?",link):
            link="unverified"
        ok=(dest==blog_url(m["blog_slug"]) if is_blog(m) else urlsplit(dest).hostname=="www.tundekozma.com")
        print("PIN_AUDIT "+path.stem+" "+entry_id(m)+" status="+p["status"]+" destination="+("own_site" if ok else "unverified")+" link="+link)


def recent_due_reservation(paths, now):
    """Allow a delayed read-only audit across Athens midnight, without extra
    Buffer calls on an empty day. Compare absolute instants across DST."""
    now = now.astimezone(dt.timezone.utc)
    for path in paths:
        if not SLOT.fullmatch(path.name):
            continue
        try:
            due = dt.datetime.strptime(path.stem, "%Y-%m-%d-%H").replace(tzinfo=TZ)
        except ValueError:
            continue
        if dt.timedelta(0) <= now - due.astimezone(dt.timezone.utc) <= dt.timedelta(hours=12):
            return True
    return False

def run():
    if sys.argv[1:]==["--audit"] and os.environ.get("GITHUB_EVENT_NAME")=="schedule":
        if not recent_due_reservation(QUEUE.glob("*.json"), dt.datetime.now(TZ)):
            print("AUDIT_SKIPPED_NO_RECENT_DUE_RESERVATION")
            return
    print("STAGE_CHANNEL",flush=True)
    api=Buffer(os.environ.get("BUFFER_API_KEY",""))
    cid,org=api.channel()
    if len(sys.argv)==2 and sys.argv[1]=="--audit":
        audit(api,cid,org); return
    require(len(sys.argv)==3 and sys.argv[1]=="--push","INVALID_ARGS")
    before=sys.argv[2]; sha=os.environ.get("GITHUB_SHA","")
    require(re.fullmatch(r"[a-f0-9]{40}",before) and re.fullmatch(r"[a-f0-9]{40}",sha),"INVALID_COMMIT")
    # Only a newly added immutable queue file can create a post. Edits and deletions
    # are not a retry mechanism. A rerun is read-only.
    changes=subprocess.check_output(["git","diff","--name-status",before,sha,"--","pinterest/queue/"],cwd=ROOT,text=True).splitlines()
    if os.environ.get("GITHUB_RUN_ATTEMPT")!="1":
        audit(api,cid,org); return
    recovery_changes=subprocess.check_output(["git","diff","--name-status",before,sha,"--","pinterest/recovery/"],cwd=ROOT,text=True).splitlines()
    if not changes and recovery_changes==["A\tpinterest/recovery/2026-12-29-12.json"]:
        # Explicit one-time owner-approved recovery. Original run failed before any Buffer mutation.
        path=ROOT/"pinterest/recovery/2026-12-29-12.json"
        original=json.loads((QUEUE/path.name).read_text())
        replacement=json.loads(path.read_text())
        require(original.get("job_id")=="522b2d9c-c511-4e01-a15a-862a055620f8","RECOVERY_WRONG_JOB")
        require({k:v for k,v in original.items() if k!="verified_at"}=={k:v for k,v in replacement.items() if k!="verified_at"},"RECOVERY_CHANGED_MANIFEST")
        print("OWNER_APPROVED_RECOVERY",flush=True)
    elif not changes and recovery_changes==["A\tpinterest/recovery/2027-01-01-12.json"]:
        # Explicit owner-approved replacement after a verified pre-mutation duplicate block.
        path=ROOT/"pinterest/recovery/2027-01-01-12.json"
        original=json.loads((QUEUE/path.name).read_text())
        replacement=json.loads(path.read_text())
        require(original.get("job_id")=="7c7f7361-b824-4201-82b6-db147f9d140e","RECOVERY_WRONG_ORIGINAL_JOB")
        require(replacement.get("job_id")=="56f60576-cc05-4348-8a6c-58b7f2b3f995","RECOVERY_WRONG_REPLACEMENT_JOB")
        print("OWNER_APPROVED_JAN1_RECOVERY",flush=True)
    elif not changes:
        audit(api,cid,org); return
    else:
        require(not recovery_changes and len(changes)==1 and changes[0].startswith("A\tpinterest/queue/"),"QUEUE_CHANGE_NOT_SINGLE_ADD")
        name=changes[0].split("\t")[1].removeprefix("pinterest/queue/")
        require(SLOT.fullmatch(name),"QUEUE_NAME_INVALID")
        path=QUEUE/name
    # The queue audit is against main at runtime; another submit cannot replace a slot.
    print("STAGE_QUEUE_AND_FEED",flush=True)
    entries=[(x,json.loads(x.read_text())) for x in QUEUE.glob("*.json")]
    recovery=ROOT/"pinterest/recovery/2027-01-01-12.json"
    if recovery.is_file():
        entries.append((recovery,json.loads(recovery.read_text())))
    jobs=json.loads(public_get(ORIGIN+"/data/jobs.json",3_000_000))["jobs"]
    now=dt.datetime.now(TZ)
    print("STAGE_MANIFEST",flush=True)
    m,due,target,cat=validate_manifest(path,now,jobs,entries)
    print("STAGE_CATEGORY_AND_IMAGE",flush=True)
    data=public_get(target.split("#")[0],1_000_000)
    if is_blog(m):
        verify_blog_page(data,target,m["blog_title"])
    imgpath="assets/pinterest/auto/"+("blog-"+path.stem if is_blog(m) else m["job_id"])+".jpg"
    image=RAW+"/"+sha+"/"+imgpath
    image_bytes=public_get(image,3_000_000)
    require(image_bytes[:3]==b"\xff\xd8\xff" and hashlib.sha256(image_bytes).hexdigest()==m["image_sha256"],"IMAGE_NOT_VERIFIED")
    print("STAGE_HISTORY_AND_CAP",flush=True)
    posts=api.posts(cid,org)
    audit_history(posts)  # Reuse pre-mutation history for prior-slot verification.
    report_candidate_duplicates(jobs,posts)
    if path==ROOT/"pinterest/recovery/2027-01-01-12.json":
        original=json.loads((QUEUE/path.name).read_text())
        require(duplicate(original["job_title"],posts),"RECOVERY_ORIGINAL_DUPLICATE_NOT_CONFIRMED")
        require(not any((p.get("metadata") or {}).get("title")==original["title"] and p.get("text")==original["description"] for p in posts),"RECOVERY_ORIGINAL_ATTEMPT_EXISTS")
    require(not post_duplicate(m,posts,due.date()),"BUFFER_BLOG_DUPLICATE" if is_blog(m) else "BUFFER_JOB_DUPLICATE")
    require(safe_mix(m,posts,due.date()),"BUFFER_DAILY_CAP_OR_MIX")
    # Refuse a collision with any pre-existing scheduled Pin, including manual ones.
    require(not any(p.get("dueAt") and p["status"] in {"scheduled","sending","sent"} and abs((instant(p["dueAt"])-due).total_seconds())<60 for p in posts),"BUFFER_SLOT_OCCUPIED")
    print("STAGE_BOARD",flush=True)
    budget=12+(len(posts)+99)//100
    require(api.free_remaining is None or api.free_remaining>=budget,"BUFFER_FREE_QUOTA_TOO_LOW_FOR_SAFE_PUBLICATION")
    bid=board_id(api,cid,cat)
    require(api.free_remaining is None or api.free_remaining>=budget-2,"BUFFER_FREE_QUOTA_TOO_LOW_FOR_SAFE_PUBLICATION")
    payload={"channelId":cid,"text":m["description"],"schedulingType":"automatic","mode":"addToQueue",
             "saveToDraft":True,"needsApproval":False,"aiAssisted":True,
             "assets":[{"image":{"url":image,"metadata":{"altText":m["alt"]}}}],
             "metadata":{"pinterest":{"boardServiceId":bid,"title":m["title"],"url":target}}}
    # Draft first: Buffer has historically accepted a URL without retaining it.
    print("CREATE_ONE_DRAFT",flush=True)
    p=success(api.call(CREATE,input=payload)["createPost"],"DRAFT")
    pid=p["id"]
    p=api.post(pid)
    require(p["status"]=="draft","DRAFT_STATUS_UNEXPECTED_DO_NOT_RETRY")
    if not verify_saved(p,target,bid,m["title"]):
        # Only edit the same draft; never create another.
        success(api.call(EDIT,input={"id":pid,"saveToDraft":True,"metadata":payload["metadata"]})["editPost"],"DRAFT_METADATA")
        p=api.post(pid)
    require(p["status"]=="draft" and verify_saved(p,target,bid,m["title"]),"DRAFT_DESTINATION_NOT_VERIFIED_NO_PUBLICATION")
    require(due-dt.datetime.now(TZ)>=dt.timedelta(minutes=3),"SLOT_TOO_CLOSE_DRAFT_ONLY")
    # Re-check all observable posts immediately before scheduling.
    posts=api.posts(cid,org)
    require(safe_mix(m,posts,due.date()) and not post_duplicate(m,[x for x in posts if x["id"]!=pid],due.date()),"FINAL_CAP_OR_DUPLICATE_DRAFT_ONLY")
    require(not any(p.get("dueAt") and p["status"] in {"scheduled","sending","sent"} and abs((instant(p["dueAt"])-due).total_seconds())<60 for p in posts),"FINAL_SLOT_OCCUPIED")
    print("SCHEDULE_ONE_VERIFIED_DRAFT",flush=True)
    try:
        success(api.call(EDIT,input={"id":pid,"saveToDraft":False,"mode":"customScheduled","dueAt":due.astimezone(dt.timezone.utc).isoformat(),"schedulingType":"automatic","metadata":payload["metadata"]})["editPost"],"SCHEDULE")
    except Exception:
        # A timeout may already have scheduled it; read only, do not repeat mutation.
        print("SCHEDULE_RESPONSE_UNCERTAIN_CHECKING")
    p=api.post(pid)
    good=p["status"]=="scheduled" and p.get("dueAt") and abs((instant(p["dueAt"])-due).total_seconds())<60 and verify_saved(p,target,bid,m["title"])
    if not good and p["status"]=="scheduled":
        # Prevent a broken destination or wrong schedule from going live.
        success(api.call(EDIT,input={"id":pid,"saveToDraft":True})["editPost"],"UNSCHEDULE")
        require(api.post(pid)["status"]=="draft","UNSCHEDULE_NOT_VERIFIED")
    require(good,"SCHEDULE_NOT_VERIFIED_DO_NOT_RETRY")
    print("PIN_SCHEDULED_VERIFIED "+due.isoformat()+" "+entry_id(m),flush=True)

if __name__=="__main__":
    try:
        run()
    except Blocked as e:
        print("::error::"+str(e));sys.exit(1)
    except Exception as e:
        # Only the standard exception class, never messages, bodies or tracebacks.
        kind=type(e).__name__
        if kind in {"HTTPError","URLError","KeyError","TypeError","ValueError","JSONDecodeError","TimeoutError","ConnectionResetError","CalledProcessError","RemoteDisconnected","OSError","AttributeError"}:
            print("DIAGNOSTIC_EXCEPTION_TYPE "+kind,flush=True)
        print("::error::UNEXPECTED_FAILURE_DO_NOT_RETRY_MUTATION");sys.exit(1)



