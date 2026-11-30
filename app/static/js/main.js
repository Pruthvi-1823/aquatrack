document.querySelectorAll('.bubbles').forEach(b=>{for(let i=0;i<22;i++){const s=document.createElement('span'),z=8+Math.random()*34;
s.style.cssText=`left:${Math.random()*100}%;width:${z}px;height:${z}px;animation-duration:${8+Math.random()*12}s;animation-delay:${-Math.random()*15}s`;b.appendChild(s)}});
