"""Short prompt instead of SYSTEM_V6 on 40 questions (RULE_PROMPT_NGAN.md). 0 API calls.  python haiku/build_short.py <isolated folder for the agents>; the key stays here."""
import json,random,re,sys,secrets,os
from pathlib import Path
H=Path(__file__).resolve().parent; O=Path(sys.argv[1]); os.environ.setdefault("SECRET_KEY",secrets.token_hex(32)); sys.path.insert(0,str(H.parents[3]/"backend"))
from app.modules.generation import generator as g
NEW="For a return (on assets, equity or capital) or a turnover ratio (including its form in days), use the average of the opening and closing balances when both are in the excerpts, otherwise the closing balance."
old=re.sub(" ?"+re.escape(NEW),"",g.SYSTEM_V6); short=(H.parent/"prompt_ngan_nhap.txt").read_text(encoding="utf-8").strip()
OFF="e004 e008 e014 e106 e116 e128 e151 e199 e205 e233 e234 e243".split(); GAP="e044 e060 e127 e229".split()
OK="e025 e050 e066 e102 e114 e134 e167 e173 e196 e249 e001 e019 e051 e056 e149 e197 e224 e225 e247 e248".split()
VI={"e059":"Ở năm tài chính 2018, mảng báo cáo nào tạo ra tỷ trọng doanh thu lớn nhất tại Amazon, AMD và Adobe, và tỷ trọng đó ở mỗi công ty là bao nhiêu? Xếp hạng ba công ty theo mức độ tập trung này.",
"e120":"Johnson & Johnson đã thu về bao nhiêu tiền mặt từ việc tách Kenvue (trước đây là mảng Sức khỏe Người tiêu dùng), tính đến ngày 30/8/2023?",
"e123":"Trong ba hoạt động kinh doanh, đầu tư và tài chính, hoạt động nào mang lại nhiều dòng tiền nhất (hoặc mất ít nhất) cho Nike trong năm tài chính 2023?",
"e143":"Doanh thu của PG&E thay đổi thế nào từ năm tài chính 2018 đến năm tài chính 2022, tính theo số tuyệt đối (triệu USD) và theo phần trăm?"}
jobs=OFF+GAP+OK+list(VI); assert len(set(jobs))==40; random.Random(40).shuffle(jobs); K=json.loads((H/"key350.json").read_text(encoding="utf-8")); key={}
for i,e in enumerate(jobs,1):
    s,u=(H/f"items/full/{e}.txt").read_text(encoding="utf-8").split("===== USER =====")
    assert s.count(old)==1,e; s=s.replace(old,short)
    if e in VI:
        q=K[e]["question"]; assert u.count(g.QUESTION_EN+q)==1,e; assert g.detect_language(VI[e])=="vi"
        u=u.replace(g.QUESTION_EN+q,"Question (Vietnamese — trả lời hoàn toàn bằng tiếng Việt ngay từ câu đầu tiên): "+VI[e])
        assert s.count(g.TOOL_LINES_V6)==1; s=s.replace(g.TOOL_LINES_V6,"\n\n"+g.LANGUAGE_VI_V6+g.TOOL_LINES_V6)
    (O/f"items/p{i:02d}.txt").write_text(s+"===== USER ====="+u,encoding="utf-8",newline="\n")
    key[f"p{i:02d}"]={"q":e,"id":K[e]["id"],"group":"off" if e in OFF else "gap" if e in GAP else "vi" if e in VI else "ok","question":VI.get(e) or K[e]["question"],"gold":K[e]["gold"]}
(H/"key_short.json").write_text(json.dumps(key,ensure_ascii=False,indent=1),encoding="utf-8"); print(len(key),"system words",len(s.split()))
