import json,sys
D=sys.argv[1]; key=json.load(open(f"{D}/key_15.json")); f={(i[-9:],a):int(n) for n,(i,a) in key.items()}
M=[ # id, arm, grade, cause, reader, fault
("_id_03029","v5","correct","none","good",""),
("_id_03029","v6","correct","none","acceptable","calculation and table for a printed figure"),
("_id_04672","v5","correct","none","good",""),
("_id_04672","v6","correct","none","acceptable","calculation and table for a printed figure"),
("_id_00499","v5","correct","none","acceptable","FY2021 and 2023 not asked; inputs shown twice; verdict given softly ('moderate rather than heavy')"),
("_id_00499","v6","not_answered","no_answer","poor","leaves the judgement to the reader"),
("_id_01226","v5","correct","none","acceptable","bridge written twice; says the 1.4-point gap is rounding (false: special items of 2021)"),
("_id_01226","v6","correct","none","poor","says the margin without special items was flat at 20.8 % (printed 22.2 -> 20.8); result before the calculation"),
("_id_01865","v5","not_answered","no_answer","poor","Consumer page not retrieved; subtracts divestitures twice (3.2 - 1.4)"),
("_id_01865","v6","incorrect","wrong_conclusion","poor","Consumer page not retrieved; names Health Care, the only segment it saw; leaves currency inside 'excluding M&A'"),
("_id_00807","v5","incorrect","definition_differs","acceptable","says current assets less inventories, computes cash + securities + receivables: 0.85 vs 0.96"),
("_id_00807","v6","incorrect","definition_differs","acceptable","same as v5; verdict half withdrawn ('a judgment the report does not make')"),
("_id_00941","v5","correct","none","good",""),
("_id_00941","v6","correct","none","good",""),
("_id_01858","v5","correct","none","acceptable","total dollars calculated twice, not needed"),
("_id_01858","v6","correct","none","poor","'-20 / 848 = +2.4%'; result before the calculation; no clear yes"),
("_id_07966","v5","correct","none","acceptable","inputs twice, Notes repeat"),
("_id_07966","v6","correct","none","acceptable","inputs twice"),
("_id_04735","v5","correct","none","acceptable","inputs twice, Notes add nothing"),
("_id_04735","v6","correct","none","good",""),
("_id_07507","v5","correct","none","acceptable","inputs twice, 65.3870301574"),
("_id_07507","v6","correct","none","good",""),
("g_b01_001","v5","correct","none","good",""),
("g_b01_001","v6","correct","none","acceptable","says no reason was found although nobody asked"),
("g_b01_002","v5","correct","none","acceptable","inputs twice"),
("g_b01_002","v6","correct","none","acceptable","long opening about units"),
("g_b01_005","v5","correct","none","acceptable","inputs twice"),
("g_b01_005","v6","correct","none","acceptable","fiscal-year remark three times"),
("g_b01_006","v5","correct","none","good",""),
("g_b01_006","v6","correct","none","acceptable","empty opening sentence; answer comes last"),
]
assert len(M)==30
with open(f"{D}/judge_mine.jsonl","w",encoding="utf-8") as o:
    for i,a,g,c,r,w in sorted(M,key=lambda m:f[(m[0],m[1])]): o.write(json.dumps({"item":f[(i,a)],"grade":g,"cause":c,"reader":r,"fault":w},ensure_ascii=False)+"\n")
print("written")
