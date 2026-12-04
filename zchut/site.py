import re,html,sys
src,out=sys.argv[1],sys.argv[2]
L=open(src,encoding='utf-8').read().split('\n')
e=lambda s:re.sub(r'\*\*(.+?)\*\*',r'<b>\1</b>',html.escape(s,quote=False))
body=[];toc=[];i=0;n=0
def flush_list(tag,items):
  body.append(f'<{tag}>'+''.join(f'<li>{e(x)}</li>' for x in items)+f'</{tag}>')
while i<len(L):
  l=L[i].rstrip()
  if l.startswith('# '):
    n+=1;t=l[2:].strip();body.append(f'</section><section class="ch" id="c{n}"><h2>{e(t)}</h2>');toc.append((n,t));i+=1;continue
  if l.startswith('## '):
    body.append(f'<h3>{e(l[3:])}</h3>');i+=1;continue
  if l.startswith('- '):
    it=[]
    while i<len(L) and L[i].startswith('- '): it.append(L[i][2:]);i+=1
    flush_list('ul',it);continue
  if re.match(r'\d+\. ',l):
    it=[]
    while i<len(L) and re.match(r'\d+\. ',L[i]): it.append(re.sub(r'^\d+\. ','',L[i]));i+=1
    flush_list('ol',it);continue
  if l.startswith('> '):
    it=[]
    while i<len(L) and L[i].startswith('> '): it.append(L[i][2:]);i+=1
    body.append('<aside class="box">'+''.join(f'<p>{e(x)}</p>' for x in it)+'</aside>');continue
  if l.startswith('|'):
    rows=[]
    while i<len(L) and L[i].startswith('|'):
      c=[x.strip() for x in L[i].strip().strip('|').split('|')]
      if not all(re.fullmatch(r'-+',x) for x in c): rows.append(c)
      i+=1
    h=rows[0];t='<div class="scroll"><table><thead><tr>'+''.join(f'<th>{e(x)}</th>' for x in h)+'</tr></thead><tbody>'
    for r in rows[1:]: t+='<tr>'+''.join(f'<td>{e(x)}</td>' for x in r)+'</tr>'
    body.append(t+'</tbody></table></div>');continue
  if l.strip(): body.append(f'<p>{e(l)}</p>')
  i+=1
b='\n'.join(body)[len('</section>'):]+'</section>'
chap=sum(1 for _,t in toc if t.startswith('פרק'))
tocs=''.join(f'<li><a href="#c{k}">{e(t)}</a></li>' for k,t in toc)
tpl=open(sys.argv[3],encoding='utf-8').read()
open(out,'w',encoding='utf-8').write(tpl.replace('%%TOC%%',tocs).replace('%%BODY%%',b).replace('%%CH%%',str(chap)))
