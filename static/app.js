const $=s=>document.querySelector(s);
const W=$('#weather');
if(W){fetch('/api/weather/'+W.dataset.id).then(r=>r.json().then(j=>({ok:r.ok,j}))).then(({ok,j})=>{
 if(!ok){W.innerHTML=`<div class="alert alert-warning mb-0">${j.error}</div>`;return}
 const c=j.current,d=j.daily;
 W.innerHTML=`<h3>${c.temperature_2m}°C <small class="fs-6">${c.label}</small></h3><p>Humidity ${c.relative_humidity_2m}% · Wind ${c.wind_speed_10m} km/h</p>`+
 '<div class="row g-2">'+d.time.map((t,i)=>`<div class="col"><div class="bg-white rounded-3 p-2 small text-center"><b>${t.slice(5)}</b><br>${d.temperature_2m_min[i]}–${d.temperature_2m_max[i]}°<br>Rain ${d.precipitation_probability_max[i]??'–'}%</div></div>`).join('')+'</div>';
}).catch(()=>W.innerHTML='<div class="alert alert-warning mb-0">Live weather is unavailable right now.</div>')}
const M=$('#map');
if(M){const m=L.map('map').setView([+M.dataset.lat,+M.dataset.lon],10);
 L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap'}).addTo(m);
 L.marker([+M.dataset.lat,+M.dataset.lon]).addTo(m).bindPopup(M.dataset.name).openPopup()}
const R=$('#rmap');
if(R){const m=L.map('rmap').setView([22,79],5);let line;
 L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{attribution:'© OpenStreetMap'}).addTo(m);
 $('#go').onclick=async()=>{const a=$('#from').selectedOptions[0].dataset,b=$('#to').selectedOptions[0].dataset,o=$('#out');
  if(a.lat==b.lat){o.textContent='Choose two different places.';return}
  o.textContent='Finding route…';
  try{const r=await(await fetch(`https://router.project-osrm.org/route/v1/driving/${a.lon},${a.lat};${b.lon},${b.lat}?overview=full&geometries=geojson`)).json();
   const x=r.routes[0];if(line)m.removeLayer(line);line=L.geoJSON(x.geometry).addTo(m);m.fitBounds(line.getBounds());
   o.innerHTML=`<b>${(x.distance/1000).toFixed(0)} km</b> · about ${Math.floor(x.duration/3600)} h ${Math.round(x.duration%3600/60)} min by road · <a target="_blank" href="https://www.google.com/maps/dir/?api=1&origin=${a.lat},${a.lon}&destination=${b.lat},${b.lon}">Open turn-by-turn directions</a>`}
  catch(e){o.textContent='No road route found. Check your connection and try again.'}}}
