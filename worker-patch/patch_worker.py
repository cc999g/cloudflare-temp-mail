#!/usr/bin/env python3
"""给 temp-mail-api 的 worker.js 打补丁：
1) parseMail 输出 Telegram HTML（锚文本保留为可点击文字，裸 URL 自动变链接）
2) 推送 / 查看邮件 / 翻页三处加 parse_mode:"HTML"
3) 全局推送失败时回退纯文本
"""
import sys

SRC = "worker.js"
OUT = "worker.patched.js"

s = open(SRC, encoding="utf-8", errors="ignore").read()
orig_len = len(s)

HELPERS = r'''var tmcEsc=e=>String(e==null?"":e).replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
var tmcAttr=e=>String(e==null?"":e).replace(/&/g,"&amp;").replace(/"/g,"&quot;").replace(/</g,"&lt;").replace(/>/g,"&gt;");
var tmcUrl=e=>{e=String(e==null?"":e).trim();return /^(https?:\/\/|mailto:)/i.test(e)?e:""};
var tmcDec=e=>String(e==null?"":e).replace(/&nbsp;/gi," ").replace(/&amp;/gi,"&").replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&quot;/gi,"\"").replace(/&#39;|&apos;/gi,"'").replace(/&#(\d+);/g,(m,c)=>String.fromCodePoint(Math.min(+c,1114111))).replace(/&#x([0-9a-f]+);/gi,(m,c)=>String.fromCodePoint(Math.min(parseInt(c,16),1114111)));
var tmcLinkify=e=>{var re=/((?:https?:\/\/|mailto:)[A-Za-z0-9\-._~:\/?#\[\]@!$&'()*+,;=%]+)/gi,out="",last=0,m;while((m=re.exec(e))){var u=m[0],tail=u.match(/[.,;:!?)\]}]+$/);if(tail){u=u.slice(0,u.length-tail[0].length)}out+=tmcEsc(e.slice(last,m.index))+'<a href="'+tmcAttr(u)+'">'+tmcEsc(u)+'</a>';last=m.index+u.length;re.lastIndex=last}out+=tmcEsc(e.slice(last));return out};
var tmcHtmlBody=html=>{var store=[];var h=String(html==null?"":html).replace(/<\s*(script|style|head|svg)[^>]*>[\s\S]*?<\s*\/\s*\1\s*>/gi," ").replace(/<!--[\s\S]*?-->/g," ").replace(/<a\b[^>]*?href\s*=\s*("|')([\s\S]*?)\1[^>]*>([\s\S]*?)<\/a>/gi,(m,q,href,inner)=>{var u=tmcUrl(tmcDec(href)),txt=tmcDec(inner.replace(/<[^>]+>/g," ")).replace(/\s+/g," ").trim();if(!txt&&/<img\b/i.test(inner)){return " "}if(!u){return " "+txt+" "}store.push({u:u,t:txt});return " \u0000"+(store.length-1)+"\u0000 "}).replace(/<\s*br\s*\/?>/gi,"\n").replace(/<\s*\/\s*(p|div|tr|td|th|li|table|section|article|header|footer|h[1-6])\s*>/gi,"\n").replace(/<[^>]+>/g," ");h=tmcDec(h).replace(/[ \t\r\f\v]+/g," ").replace(/\n\s+/g,"\n").replace(/\n{3,}/g,"\n\n").trim();var parts=h.split(/\u0000(\d+)\u0000/),out="";for(var i=0;i<parts.length;i++){if(i%2===0){out+=tmcLinkify(parts[i])}else{var a=store[+parts[i]];if(a){out+='<a href="'+tmcAttr(a.u)+'">'+tmcEsc(a.t||a.u)+'</a>'}}}return out};
var tmcTrunc=(h,lim)=>{var out="",vis=0,inTag=false,openA=0;for(var i=0;i<h.length;i++){var ch=h[i];if(ch==="<"){inTag=true;out+=ch;if(h.startsWith("<a ",i)){openA++}if(h.startsWith("</a>",i)&&openA>0){openA--}continue}if(inTag){out+=ch;if(ch===">"){inTag=false}continue}if(ch==="&"){var semi=h.indexOf(";",i);if(semi>-1&&semi-i<8){out+=h.slice(i,semi+1);i=semi;vis++;continue}}if(vis>=lim){break}out+=ch;vis++}if(openA>0){out+="</a>"}return out};
'''

NEW_ID = r'''var ID=i(async(t,e,r,n,s)=>{if(!e.rawEmail)return{};try{var o=await Lt(e),a="";if(o?.html){a=tmcHtmlBody(o.html)}if(!a){a=tmcLinkify(o?.text||"")}if(!a){a=tmcEsc(t.TgParseFailedViewInAppMsg)}var cut=tmcTrunc(a,1e3);if(cut.length<a.length){cut+="\n\n...\n"+tmcEsc(t.TgMsgTooLongMsg)}var head=tmcEsc(Rye(t,s))+"From: "+tmcEsc(o?.sender||t.TgNoSenderMsg)+"\nTo: "+tmcEsc(r)+"\n"+(n?"Date: "+tmcEsc(n)+"\n":"")+"Subject: "+tmcEsc(o?.subject)+"\nContent:\n";return{isHtml:!0,mail:head+cut}}catch(o){return{isHtml:!0,mail:tmcEsc(t.TgParseMailFailedMsg)+" "+tmcEsc(o&&o.message)}}},"parseMail");'''


def once(old, new, s):
    assert s.count(old) == 1, f"match count={s.count(old)} for: {old[:60]}"
    return s.replace(old, new)


# 1) 替换 parseMail
start = s.find("var ID=i(async(t,e,r,n,s)=>{")
assert start > 0
end = s.find('},"parseMail");', start)
assert end > 0
s = s[:start] + HELPERS + NEW_ID + s[end + len('},"parseMail");'):]

# 2) 三处 parse_mode
s = once('p.editMessageText(N||g.TgNoMailMsg,{',
         'p.editMessageText(N||g.TgNoMailMsg,{parse_mode:"HTML",', s)
s = once('p.reply(N||g.TgNoMailMsg,{',
         'p.reply(N||g.TgNoMailMsg,{parse_mode:"HTML",', s)
s = once('p.editMessageText(w||f.TgNoMailMsg,{',
         'p.editMessageText(w||f.TgNoMailMsg,{parse_mode:"HTML",', s)

# 3) 全局推送加 HTML + 失败回退纯文本
s = once(
    'f.telegram.sendMessage(h,b,{...ke.Markup.inlineKeyboard([...w])})',
    'f.telegram.sendMessage(h,b,{parse_mode:"HTML",...ke.Markup.inlineKeyboard([...w])}).catch(async()=>{try{await f.telegram.sendMessage(h,String(b).replace(/<[^>]+>/g,""),{...ke.Markup.inlineKeyboard([...w])})}catch(_){}})',
    s)

# 去掉失效的 sourcemap 引用（新代码无法映射，留着头会 404 噪音）
s = s.replace("//# sourceMappingURL=worker.js.map\n", "")

open(OUT, "w", encoding="utf-8").write(s)
print(f"ok: {orig_len} -> {len(s)} bytes")
for k in ['parse_mode:"HTML"', "tmcHtmlBody", "tmcTrunc", "catch(_){}"]:
    print(f"  {k}: {s.count(k)}")
