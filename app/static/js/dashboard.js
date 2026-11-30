fetch('/api/dashboard').then(r=>r.json()).then(d=>{
 const pal=['#0a5a9c','#1ba8d8','#22d3ee','#06335c','#7dd3fc','#12a594','#f5a524','#a5b4fc','#94a3b8'];
 new Chart(document.getElementById('cCat'),{type:'doughnut',data:{labels:d.categories.labels,datasets:[{data:d.categories.data,backgroundColor:pal}]},options:{cutout:'62%',plugins:{legend:{position:'bottom'}}}});
 new Chart(document.getElementById('cDay'),{type:'line',data:{labels:d.daily.labels,datasets:[{label:'Litres',data:d.daily.data,borderColor:'#1ba8d8',backgroundColor:'rgba(34,211,238,.2)',fill:true,tension:.4}]},options:{plugins:{legend:{display:false}}}});
 new Chart(document.getElementById('cMon'),{type:'bar',data:{labels:d.monthly.labels,datasets:[{label:'Litres',data:d.monthly.data,backgroundColor:'#0a5a9c',borderRadius:8}]},options:{plugins:{legend:{display:false}}}});
});
