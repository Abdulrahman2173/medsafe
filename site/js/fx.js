/* MedSafe interactive 3D layer: tilt, click reactions, icon motion. Respects reduced motion; tilt only with a fine pointer. */
(function(){
var RM=matchMedia("(prefers-reduced-motion: reduce)").matches,FINE=matchMedia("(pointer:fine)").matches;
var T=".card,.quick a,.tile,.res,.item.pick,.stats>*";
document.documentElement.classList.add("fx");
if(!RM){var bg=document.createElement("div");bg.className="bgfx";bg.setAttribute("aria-hidden","true");bg.innerHTML="<i></i><i></i><i></i>";document.body.prepend(bg)}
var raf=0,last=null;
if(FINE&&!RM){
document.addEventListener("pointermove",function(e){var t=e.target.closest&&e.target.closest(T);if(last&&last!==t){reset(last)}last=t;if(!t)return;if(raf)return;raf=requestAnimationFrame(function(){raf=0;var r=t.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;t.classList.add("tilt");t.style.setProperty("--ry",(x*10).toFixed(2)+"deg");t.style.setProperty("--rx",(-y*10).toFixed(2)+"deg");t.style.setProperty("--ty","-4px");t.style.setProperty("--gx",(x*100+50)+"%");t.style.setProperty("--gy",(y*100+50)+"%")})},{passive:true});
document.addEventListener("pointerout",function(e){var t=e.target.closest&&e.target.closest(T);if(t&&!t.contains(e.relatedTarget))reset(t)},{passive:true})}
function reset(t){t.style.setProperty("--rx","0deg");t.style.setProperty("--ry","0deg");t.style.setProperty("--ty","0px");t.style.removeProperty("--sc")}
var COL=["#54ACBF","#023859","#023859","#3F6A80","#F0FBFD"];
document.addEventListener("pointerdown",function(e){
var t=e.target.closest&&e.target.closest("button,a,.tile,.chip,.card,.btn,.cta,.mini,label.btn");if(!t||t.disabled)return;
t.classList.add("pressed");setTimeout(function(){t.classList.remove("pressed")},180);
var ic=t.querySelector&&t.querySelector(".ico,.ti,.logo");if(ic&&!RM){ic.classList.remove("spin");void ic.offsetWidth;ic.classList.add("spin")}
if(RM)return;
var r=document.createElement("span");r.className="rip";var b=t.getBoundingClientRect();var s=Math.max(b.width,b.height)*1.4;r.style.cssText="left:"+(e.clientX-b.left-s/2)+"px;top:"+(e.clientY-b.top-s/2)+"px;width:"+s+"px;height:"+s+"px";
var cs=getComputedStyle(t);if(cs.position==="static")t.style.position="relative";if(cs.overflow==="visible")t.style.overflow="hidden";t.appendChild(r);setTimeout(function(){r.remove()},650);
for(var i=0;i<8;i++){var p=document.createElement("span");p.className="spk";var a=Math.PI*2*i/8+Math.random()*.5,d=28+Math.random()*34;p.style.cssText="left:"+e.clientX+"px;top:"+e.clientY+"px;background:"+COL[i%COL.length];document.body.appendChild(p);
(function(p,a,d){var an=p.animate([{transform:"translate(-50%,-50%) scale(1)",opacity:1},{transform:"translate(calc(-50% + "+Math.cos(a)*d+"px),calc(-50% + "+Math.sin(a)*d+"px)) scale(.2)",opacity:0}],{duration:520,easing:"cubic-bezier(.2,.7,.3,1)"});an.onfinish=function(){p.remove()}})(p,a,d)}
},{passive:true});
document.addEventListener("animationend",function(e){if(e.animationName==="spin3d")e.target.classList.remove("spin")});
})();
