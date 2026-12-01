import re
def split(body):
    pat=re.compile(r'<(w:p|w:tbl|w:sectPr|w:sdt)[ >]')
    out=[];pos=0
    while True:
        m=pat.search(body,pos)
        if not m: break
        tag=m.group(1);depth=0;j=None
        t=re.compile(r'<(/?)'+tag+r'([ >/])')
        for mm in t.finditer(body,m.start()):
            end=body.index('>',mm.start())
            if mm.group(1)=='':
                if body[end-1]=='/':
                    if depth==0: j=end+1;break
                    continue
                depth+=1
            else:
                depth-=1
                if depth==0: j=end+1;break
        out.append((m.start(),j));pos=j
    return out
