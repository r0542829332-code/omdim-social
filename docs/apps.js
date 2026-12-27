/* פס ניווט משותף לכל האפליקציות · Shared nav bar for all apps.
   אפליקציה חדשה = שורה חדשה במערך APPS בלבד. */
(function(){
  var APPS=[
    ["apps","כל האפליקציות","All apps"],
    ["hamelech","המלך","HaMelech"],
    ["meser","מסר השעה","Meser HaSha'a"],
    ["mila","מילה שבונה","Mila Shebona"],
    ["math","תרגיל חשבון ביום","Daily math"],
    ["challenge","אתגר 21 יום על הרגליים","21-Day Balance Challenge"],
    ["google-tools","מה הכלי שלי? כלי גוגל לעסק","Google tools finder"],
    ["books","כל הספרים","All books"]
  ];
  if(document.getElementById("oa-apps"))return;
  var BASE="/omdim-social/";
  var path=location.pathname;
  var css="#oa-apps{position:relative;z-index:5;background:#141a33;color:#e9e4d4;font:13px/1.4 Heebo,Arial,sans-serif;direction:rtl;padding:6px 10px;border-bottom:1px solid #c99a2e}"+
    "#oa-apps .oa-in{max-width:980px;margin:0 auto;display:flex;flex-wrap:wrap;align-items:center;gap:4px 6px}"+
    "#oa-apps .oa-t{font-weight:700;color:#f3e2b3;margin-inline-end:4px;white-space:nowrap}"+
    "#oa-apps a,#oa-apps span.oa-cur{display:inline-block;padding:3px 9px;border-radius:14px;text-decoration:none;color:#e9e4d4;border:1px solid rgba(201,154,46,.45);white-space:nowrap}"+
    "#oa-apps a:hover,#oa-apps a:focus-visible{background:rgba(201,154,46,.25);outline:none}"+
    "#oa-apps span.oa-cur{background:#c99a2e;color:#141a33;font-weight:700;border-color:#c99a2e}"+
    "#oa-apps small{opacity:.75;font-size:.85em;direction:ltr;unicode-bidi:isolate}"+
    "@media print{#oa-apps{display:none}}";
  var st=document.createElement("style");st.textContent=css;document.head.appendChild(st);
  var nav=document.createElement("nav");
  nav.id="oa-apps";nav.setAttribute("aria-label","האפליקציות שלי · My apps");
  var h='<div class="oa-in"><span class="oa-t">האפליקציות שלי · <span dir="ltr">My apps</span></span>';
  APPS.forEach(function(a){
    var href=BASE+a[0]+"/";
    var label=a[1]+' · <small>'+a[2]+'</small>';
    if(path.indexOf("/"+a[0]+"/")>-1)h+='<span class="oa-cur" aria-current="page">'+label+'</span>';
    else h+='<a href="'+href+'">'+label+'</a>';
  });
  nav.innerHTML=h+'</div>';
  document.body.insertBefore(nav,document.body.firstChild);
})();
