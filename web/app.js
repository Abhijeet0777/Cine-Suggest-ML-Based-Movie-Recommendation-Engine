"use strict";
const $=id=>document.getElementById(id), fmt=n=>Number(n).toLocaleString(), html=s=>String(s??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let source="bollywood",state=null,active="discover",current=null,benchmark=null,requestId=0,toastTimer;
async function api(path,options={}){let r=await fetch(path,options);if(!r.ok){let j=await r.json().catch(()=>({detail:r.statusText}));throw Error(typeof j.detail==="string"?j.detail:JSON.stringify(j.detail))}return r.json()}
const params=()=>"?source="+encodeURIComponent(source);
function toast(msg){$("toast").textContent=msg;$("toast").classList.remove("hidden");clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").classList.add("hidden"),4500)}
function post(path,data){return api(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)})}
function show(id,on){$(id).classList.toggle("hidden",!on)}
async function refresh(){state=await api("/api/status"+params());show("setup",!state.ready);show("discovery",state.ready);$("source-label").textContent=source==="bollywood"?"Bollywood":"Hollywood · IMDb > 7";document.querySelectorAll("[data-market]").forEach(b=>b.classList.toggle("chosen",b.dataset.market===source));$("hero-action").textContent=state.ready?"Explore the catalog →":"Set up MovieLens →";if(!state.ready)return;highlight(tab);for(let [id,x] of [["movie-count",state.movies],["rating-count",state.best],["mine-count",state.personal_ratings],["saved-count",state.saved],["nav-count",state.library_count]])$(id).textContent=fmt(x);let prev=$("genre").value;$("genre").innerHTML='<option value="">All genres</option>'+state.genres.map(x=>'<option>'+html(x)+'</option>').join("");if(state.genres.includes(prev))$("genre").value=prev;$("export-library").href="/api/library.csv"+params();if(active==="discover")await discover();if(active==="library")await library()}
const tones={"Sci-Fi":"#283f58","Drama":"#523643","Comedy":"#665127","Action":"#713d29","Adventure":"#355447","Thriller":"#443b57","Romance":"#68384e","Animation":"#365c5b","Horror":"#3b293e","Crime":"#384552","Documentary":"#365a4a"};
function displayTitle(title){return title.replace(/, (The|An|A)(?=\s*\(\d{4}\)\s*$|$)/i, (match,article,offset,full)=>"").replace(/^(.*)$/, (_,name)=>{const match=title.match(/, (The|An|A)(?=\s*\(\d{4}\)\s*$|$)/i);return match?match[1]+" "+name:name})}
function poster(m){
 if(!/^\d+$/.test(m.imdb||""))return "";
 return '<img class="poster" loading="lazy" src="/poster/'+m.imdb+'" alt="'+html(m.title)+' poster">';
}
document.addEventListener("error",e=>{if(e.target.classList?.contains("poster"))e.target.remove()},true);
function card(m){let genre=m.genres[0]||"Film", year=m.title.match(/\((\d{4})\)\s*$/),title=displayTitle(m.title).replace(/\s*\(\d{4}\)\s*$/,"");return '<article class="film-card">'+poster(m)+'<div class="film-cover" style="--tone:'+ (tones[genre]||"#564739")+'"><span class="genre">'+html(genre)+'</span><strong>'+html(title)+'</strong><span class="year">'+(year?year[1]:"Catalog title")+'</span></div><div class="film-info"><div class="rating">'+scoreLabel(m)+'</div><div class="reason">'+html(m.reason||m.genres.slice(0,3).join(" · "))+(m.rating?' · Your rating '+m.rating+'/5':'')+'</div><div class="film-actions"><button class="secondary details" data-detail="'+html(m.movie_id)+'">View film</button><button class="icon-btn '+(m.saved?"saved":"")+'" data-save="'+html(m.movie_id)+'" data-value="'+(!m.saved)+'" aria-label="'+(m.saved?"Remove from watchlist":"Save to watchlist")+'">'+(m.saved?"✓":"＋")+'</button></div></div></article>'}
function scoreLabel(m){return m.score?"★ "+m.score.toFixed(1)+" / 10 IMDb":"View IMDb details"}
let onlineTimer;
function worldwide(q,id,genre,queryType){
 clearTimeout(onlineTimer);
 const visible=!!q&&!genre&&queryType==="title";
 show("world",visible);
 $("world-grid").replaceChildren();
 if(!visible)return;
 $("world-note").textContent="Searching Cinemeta across all languages and ratings…";
 onlineTimer=setTimeout(async()=>{
 try{
 const rows=await api("/api/world"+params()+"&q="+encodeURIComponent(q));
 if(id!==requestId)return;
 $("world-note").textContent=rows.length?"All ratings · Saves go to your current collection":"No additional matches. Try another spelling.";
 $("world-grid").innerHTML=rows.map(card).join("");
 }catch(e){if(id===requestId)$("world-note").textContent=e.message}
 },350);
}
async function discover(append=false){
 if(!state?.ready)return;
 const id=++requestId,q=$("query").value.trim(),genre=$("genre").value;
 const offset=append===true?$("film-grid").children.length:0;
 if(!offset){clearTimeout(onlineTimer);show("world",false)}
 show("sort",false);show("minimum",!!(q||genre)&&source==="real");show("method",!(q||genre));show("more",false);
 try{
 const data=await api("/api/movies"+params()+"&"+new URLSearchParams({q,genre,method:$("method").value,order:$("sort").value,minimum:source==="real"?$("minimum").value:0,offset}));
 if(id!==requestId)return;
 if(!offset)worldwide(q,id,genre,data.query_type);
 const exact=data.movies.some(m=>m.title.replace(/\s*\(\d{4}\)$/,"").toLowerCase()===q.toLowerCase());
 if(exact)$("film-grid").after($("world"));else $("film-grid").before($("world"));
 $("world").lastElementChild.hidden=exact;
 $("result-title").textContent=q||genre?"Search results":source==="bollywood"?"Bollywood films":"Hollywood films";
 $("result-subtitle").textContent=data.total+" featured films · IMDb scores via Cinemeta · Dec 2026";
 if(!offset)$("film-grid").replaceChildren();
 $("film-grid").insertAdjacentHTML("beforeend",data.movies.length?data.movies.map(card).join(""):'<div class="empty">No featured matches in this collection. Try another genre or search by title.</div>');
 show("more",offset+data.movies.length<data.total)
 }catch(e){toast(e.message)}
}
$("more").onclick=()=>discover(true);$("minimum").onchange=$("sort").onchange=()=>discover();
let tab="top",ticket=0;
function events(mid,type){
 const k="cine-week-"+source;
 let rows=JSON.parse(localStorage.getItem(k)||"[]").filter(r=>Date.now()-r.time<604800000);
 if(mid)rows.push({mid,type,time:Date.now()});
 localStorage.setItem(k,JSON.stringify(rows));return rows;
}
async function highlight(kind){
 tab=kind;const t=++ticket;
 document.querySelectorAll("[data-kind]").forEach(b=>b.classList.toggle("chosen",b.dataset.kind===kind));
 $("rail").replaceChildren();$("caption").textContent="Loading films…";
 try{
 let rows,caption;
 if(kind==="now"){
 rows=await api("/api/current");
 caption="Cinemeta Top · refreshed hourly · opens IMDb. Popularity rank, not verified viewing figures.";
 }else if(["views","recent"].includes(kind)){
 let n=new Map();
 for(let r of events().filter(r=>r.type===kind))n.set(r.mid,(n.get(r.mid)||0)+1);
 rows=await Promise.all([...n].sort((a,b)=>b[1]-a[1]).slice(0,12).map(async ([mid,count])=>({... (await api("/api/movies/"+mid+params())).movie,count})));
 caption="Last 7 days on this browser · "+(kind==="views"?"film detail opens":"rating submissions");
 }else{
 rows=await api("/api/highlights"+params()+"&kind="+kind);
 caption="IMDb scores via Cinemeta · December 2026";
 }
 if(t!==ticket)return;
 $("caption").textContent=caption;
 $("rail").innerHTML=rows.map(m=>{
 const tag=m.movie_id?'button data-detail="'+html(m.movie_id)+'"':'a target="_blank" rel="noopener" href="https://www.imdb.com/title/tt'+html(m.imdb)+'/"';
 return '<'+tag+'>'+poster(m)+'<strong>'+html(displayTitle(m.title))+'</strong><small>'+html(m.count?m.count+(kind==="views"?" opens":" ratings"):m.movie_id?scoreLabel(m):m.year+(m.score?" · IMDb "+m.score:""))+'</small></'+(m.movie_id?'button':'a')+'>'
 }).join("")||'<p>'+(kind==="now"?"Current feed unavailable. Try Highest rated.":"No activity yet for this selection.")+'</p>';
 }catch(e){if(t===ticket)$("caption").textContent=e.message}
}
$("tabs").onclick=e=>{if(e.target.dataset.kind)highlight(e.target.dataset.kind)};
$("anchor").before($("highlights"));
async function library(){if(!state?.ready){$("library-grid").innerHTML='<div class="empty">Set up a catalog in Discover first.</div>';return}let rows=await api("/api/library"+params());$("library-grid").innerHTML=rows.length?rows.map(card).join(""):'<div class="empty">Your library is empty. Save or rate a film in Discover.</div>'}
async function page(name){active=name;for(let p of ["discover","library","lab"])show(p,p===name);document.querySelectorAll(".nav").forEach(el=>el.classList.toggle("active",el.dataset.page===name));$("page-label").textContent={discover:"Discover",library:"My library",lab:"Model lab"}[name];if(name==="library")await library();if(name==="discover"&&state?.ready)await discover();show("evaluate",false);if(name==="lab"&&!benchmark){benchmark=await api("/api/reference");renderLab(benchmark,true)}window.scrollTo(0,0)}
async function detail(mid){try{let data=await api("/api/movies/"+encodeURIComponent(mid)+params());let m=data.movie;current=m;$("detail-title").textContent=displayTitle(m.title);$("detail-genre").textContent=m.genres.join(" · ");$("detail-body").innerHTML=poster(m)+'<p class="accent">'+scoreLabel(m)+'</p>'+watch(m)+'<p>Your rating</p><div class="stars">'+[1,2,3,4,5].map(n=>'<button class="'+(m.rating>=n?"on":"")+'" data-rate="'+n+'" aria-label="Rate '+n+' out of 5">★</button>').join("")+'</div><div class="film-actions"><button class="primary" data-save="'+html(mid)+'" data-value="'+(!m.saved)+'">'+(m.saved?"Remove from watchlist":"Save to watchlist")+'</button>'+(m.rating?'<button class="secondary" id="clear-rating">Clear rating</button>':"")+(m.imdb?'<a class="secondary" href="https://www.imdb.com/title/tt'+html(m.imdb)+'/" target="_blank" rel="noopener">IMDb ↗</a>':"")+'</div>'+(data.related.length?"<h3>More like this</h3>":"");$("related-grid").innerHTML=data.related.map(r=>'<button data-detail="'+html(r.movie_id)+'">'+html(r.title)+'<br><small>'+html(r.reason)+'</small></button>').join("");if(!$("film-dialog").open)$("film-dialog").showModal()}catch(e){toast(e.message)}}
function renderLab(b,reference){$("lab-caption").textContent=(reference?"Measured reference · ":"Your run · ")+fmt(b.evaluated_users)+" evaluated users · "+fmt(b.train_ratings)+" training ratings · K="+b.k;$("chart").innerHTML=Object.entries(b.metrics).map(([key,m])=>'<div class="barrow"><span>'+html(key)+'</span><div class="bartrack"><div class="barfill" style="width:'+m.hit_rate*100+'%"></div></div><strong>'+(m.hit_rate*100).toFixed(1)+'%</strong></div>').join("");$("benchmark-table").innerHTML='<div class="table-wrap"><table><thead><tr><th>Model</th><th>Hit rate</th><th>Recall</th><th>NDCG</th><th>MRR</th></tr></thead><tbody>'+Object.entries(b.metrics).map(([key,m])=>'<tr><td>'+html(key)+'</td>'+["hit_rate","recall","ndcg","mrr"].map(k=>'<td>'+m[k].toFixed(3)+'</td>').join("")+'</tr>').join("")+'</tbody></table></div>'}
document.addEventListener("click",async e=>{let b=e.target.closest("button");if(!b)return;try{if(b.dataset.page){await page(b.dataset.page);return}if(b.dataset.detail){events(b.dataset.detail,"views");if(tab==="views")highlight(tab);await detail(b.dataset.detail);return}if(b.dataset.save){await post("/api/movies/"+encodeURIComponent(b.dataset.save)+params(),{saved:b.dataset.value==="true"});toast(b.dataset.value==="true"?"Saved to your watchlist":"Removed from watchlist");await refresh();if($("film-dialog").open&&current)await detail(current.movie_id);return}if(b.dataset.rate&&current){await post("/api/movies/"+encodeURIComponent(current.movie_id)+params(),{rating:Number(b.dataset.rate)});events(current.movie_id,"recent");toast("Rating saved");await refresh();await detail(current.movie_id);return}if(b.id==="clear-rating"&&current){await post("/api/movies/"+encodeURIComponent(current.movie_id)+params(),{clear_rating:true});await refresh();await detail(current.movie_id)}}catch(err){toast(err.message)}});
$("close-dialog").onclick=()=>$("film-dialog").close();$("accept").onchange=()=>{$("download").disabled=!$("accept").checked};$("download").onclick=async()=>{let b=$("download");b.disabled=true;b.textContent="Downloading & indexing…";try{await post("/api/setup",{accepted:true});source="real";await refresh();toast("MovieLens is ready")}catch(e){toast(e.message)}finally{b.textContent="Download MovieLens";b.disabled=!$("accept").checked}};$("demo").onclick=async()=>{source="demo";await refresh();toast("Offline test data has synthetic ratings")};async function changeMarket(value){
 source=value;localStorage.setItem("cineMarket",value);$("query").value="";$("genre").value="";$("method").value="rating";tab="top";await refresh();
}
$("markets").onclick=e=>{if(e.target.dataset.market)changeMarket(e.target.dataset.market)};
$("switch").onclick=async()=>{await page("discover");await changeMarket(source==="bollywood"?"hollywood":"bollywood")};
$("switch-mobile").onclick=()=>$("switch").click();
function watch(m){
 const q=encodeURIComponent(m.title.replace(/\s*\(\d{4}\)$/,""));
 const url=m.slug?"https://www.justwatch.com/in/movie/"+encodeURIComponent(m.slug):"https://www.justwatch.com/in/search?q="+q;
 const link=(label,url)=>'<a target="_blank" rel="noopener" href="'+html(url)+'">'+html(label)+' ↗</a>';
 return '<section class="watch"><b>Where to watch · India</b><p>'+(m.providers.length?html(m.providers.join(" · "))+"<br><small>JustWatch India · Dec 2026. Availability can change.</small>":"No verified listing saved. Check the current offers below.")+'</p>'+link("Check JustWatch India",url)+'<p>Search services</p>'+link("Netflix","https://www.netflix.com/search?q="+q)+link("Prime Video","https://www.primevideo.com/search/ref=atv_nb_sr?phrase="+q)+link("JioHotstar","https://www.hotstar.com/in/explore?search_query="+q)+'</section>';
}
$("hero-action").onclick=()=>{(state?.ready?$("query"):$("setup")).scrollIntoView({behavior:"smooth"})};let timer;$("query").oninput=()=>{clearTimeout(timer);timer=setTimeout(discover,180)};$("genre").onchange=discover;$("method").onchange=discover;$("evaluate").onclick=async()=>{if(!state?.ready){toast("Set up the catalog first");return}let b=$("evaluate");b.disabled=true;b.textContent="Evaluating…";try{benchmark=await post("/api/benchmark"+params()+"&k=10",{});renderLab(benchmark,false);toast("Evaluation complete")}catch(e){toast(e.message)}finally{b.disabled=false;b.textContent="Run evaluation →"}};$("benchmark-export").onclick=()=>{if(!benchmark)return;let link=document.createElement("a");link.href=URL.createObjectURL(new Blob([JSON.stringify(benchmark,null,2)],{type:"application/json"}));link.download="cinesuggest-benchmark.json";link.click();setTimeout(()=>URL.revokeObjectURL(link.href),1000)};if(localStorage.getItem("cineMarket")==="hollywood")source="hollywood";refresh().catch(e=>toast(e.message));
