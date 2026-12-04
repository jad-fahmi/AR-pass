/* Separate 3D preview and markerless WebXR experience. The MindAR page is not changed. */
(() => {
  'use strict';
  const $ = s => document.querySelector(s), scene = $('a-scene'), world = $('#world'), diorama = $('#diorama');
  const cam = $('#camera'), reticle = $('#reticle'), room = $('#room'), msg = $('#message'), status = $('#arStatus'), reset = $('#reset');
  const details = $('#details'), ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  const look = new THREE.Vector3(0,.50,0), previewPos = new THREE.Vector3(0,1.05,2.85);
  const ring = reticle.object3D; let ready = false, supported = false, session = null, hitSource = null, hit = null, anchor = null, placed = false, placeRequested = false, pending = false, epoch = 0, pointer = null, startYaw = 0, plane = null, clouds = null;
  const reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const cards = [...document.querySelectorAll('.card')];
  const setStatus = text => { if (status.textContent !== text) status.textContent = text; };
  function updateButton() { room.disabled = !ready || !supported || pending; }
  function openCard(index) { $('#cardImage').src = `./assets/card${index}.png`; details.hidden = false; $('#closeCard').focus(); }
  $('#closeCard').onclick = () => { details.hidden = true; };
  details.addEventListener('click', e => { if(e.target === details) details.hidden = true; });
  window.addEventListener('keydown', e => { if(e.key === 'Escape') details.hidden = true; });
  function pick(raycaster) {
    scene.object3D.updateMatrixWorld(true);
    const meshes = cards.map(c => c.getObject3D('mesh')).filter(Boolean);
    const result = raycaster.intersectObjects(meshes, false)[0];
    if (!result) return;
    const card = cards.find(c => c.getObject3D('mesh') === result.object);
    if(card) openCard(card.dataset.card);
  }
  function previewCamera() { cam.object3D.position.copy(previewPos); cam.object3D.lookAt(look); }
  function resetAnchor() { if (anchor) { try { anchor.delete(); } catch (_) {} anchor = null; } }
  function resetPlacement() { epoch++; resetAnchor(); placed = false; placeRequested = false; hit = null; ring.visible = false; world.object3D.visible = false; reset.hidden = true; setStatus('Move your phone to find a flat surface.'); }
  function setPose(obj, pose) { obj.position.copy(pose.transform.position); obj.quaternion.copy(pose.transform.orientation); }
  function place(frame, result) {
    const ref = scene.renderer.xr.getReferenceSpace(); const pose = result.getPose(ref);
    if (!pose) return;
    resetAnchor(); const myEpoch = ++epoch;
    // Anchor at the horizontal hit position and face the airport towards the user.
    const viewer = frame.getViewerPose(ref), p = pose.transform.position;
    world.object3D.position.copy(p); world.object3D.quaternion.identity();
    if (viewer) { const v = viewer.transform.position; world.object3D.rotation.y = Math.atan2(v.x-p.x,v.z-p.z); }
    world.object3D.visible = true; placed = true; ring.visible = false; reset.hidden = false;
    setStatus('Walk around the airport or tap a card.');
    if (typeof result.createAnchor === 'function') result.createAnchor().then(a => { if (myEpoch === epoch && placed && session) anchor = a; else a.delete(); }).catch(() => {});
  }
  function select(e) {
    if (!session || !details.hidden) return;
    if (!placed) { if(hit) placeRequested = true; return; }
    const ref = scene.renderer.xr.getReferenceSpace(), pose = e.frame.getPose(e.inputSource.targetRaySpace, ref);
    if (!pose) return;
    ray.ray.origin.copy(pose.transform.position);
    ray.ray.direction.set(0,0,-1).applyQuaternion(new THREE.Quaternion().copy(pose.transform.orientation)).normalize();
    pick(ray);
  }
  // Prevent overlay buttons from also generating WebXR select events.
  $('#overlay').addEventListener('beforexrselect', e => { if(e.target.closest && e.target.closest('button,a,#details')) e.preventDefault(); });
  function end() {
    epoch++; resetAnchor(); if(hitSource) { try { hitSource.cancel(); } catch(_) {} }
    hitSource = hit = null; session = null; placed = placeRequested = pending = false; ring.visible = false; details.hidden = true;
    document.body.classList.remove('in-ar'); world.object3D.position.set(0,0,0); world.object3D.rotation.set(0,0,0); world.object3D.visible = true; diorama.object3D.rotation.y = 0;
    previewCamera(); updateButton();
  }
  async function begin() {
    const active = scene.renderer.xr.getSession(); if(!active || active === session) return;
    session = active; pending = false; document.body.classList.add('in-ar'); details.hidden = true;
    cam.object3D.position.set(0,0,0); cam.object3D.rotation.set(0,0,0); diorama.object3D.rotation.y = 0;
    resetPlacement(); active.addEventListener('select', select); active.addEventListener('end', end, {once:true});
    try { const viewer = await active.requestReferenceSpace('viewer'); const source = await active.requestHitTestSource({space:viewer}); if (session === active) hitSource = source; else source.cancel(); }
    catch(e) { console.error(e); msg.textContent='Surface detection could not start. Try again or scan the boarding pass.'; if(session===active) await active.end().catch(()=>{}); }
  }
  function tick(time) {
    if (!reduced && plane) { const t=time*.0004, x=.72*Math.cos(t), z=.22+.34*Math.sin(t); plane.position.set(x,1+.03*Math.sin(t*2),z); plane.rotation.set(0,Math.atan2(-.34*Math.cos(t),-.72*Math.sin(t)),0); plane.rotateX(-.3); plane.rotateZ(.14); }
    if (!reduced && clouds) clouds.position.y=Math.sin(time*.0006)*.008;
    if (!session || !scene.frame) return;
    const frame = scene.frame, ref = scene.renderer.xr.getReferenceSpace(); if(!ref) return;
    if(placed) { if(anchor) { try { const p=frame.getPose(anchor.anchorSpace,ref); if(p) world.object3D.position.copy(p.transform.position); } catch(_){} } return; }
    if(!hitSource) return;
    hit = null;
    for(const result of frame.getHitTestResults(hitSource)) {
      const pose = result.getPose(ref); if(!pose) continue;
      const normal = new THREE.Vector3(0,1,0).applyQuaternion(new THREE.Quaternion().copy(pose.transform.orientation));
      if(normal.y < .85) continue; // floor or table; not a wall
      hit = result; setPose(ring,pose); ring.rotateX(-Math.PI/2); ring.visible = true; break;
    }
    if(!hit) ring.visible = false;
    if(placeRequested) { placeRequested = false; if(hit) { place(frame,hit); return; } }
    setStatus(hit ? 'Tap the surface to place the airport.' : 'Move your phone to find a flat surface.');
  }
  AFRAME.registerComponent('room-frame', {tick});
  // Set up on the scene only after the A-Frame component has been registered.
  function setup() {
    scene.setAttribute('room-frame',''); previewCamera();
    const canvas = scene.canvas;
    canvas.style.touchAction='none';
    canvas.addEventListener('pointerdown', e => { if(session || !details.hidden) return; pointer={id:e.pointerId,x:e.clientX,y:e.clientY,moved:false}; startYaw=diorama.object3D.rotation.y; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => { if(!pointer || pointer.id!==e.pointerId || session) return; const dx=e.clientX-pointer.x,dy=e.clientY-pointer.y; if(Math.hypot(dx,dy)>5) pointer.moved=true; if(pointer.moved) diorama.object3D.rotation.y=startYaw+dx*.008; });
    canvas.addEventListener('pointerup', e => { if(!pointer || pointer.id!==e.pointerId) return; const tap=!pointer.moved; pointer=null; if(!tap || session) return; const r=canvas.getBoundingClientRect(); ndc.set((e.clientX-r.left)/r.width*2-1,-(e.clientY-r.top)/r.height*2+1); scene.camera.updateMatrixWorld(true); ray.setFromCamera(ndc,scene.camera); pick(ray); });
    canvas.addEventListener('pointercancel', () => {pointer=null;});
    scene.renderer.xr.addEventListener('sessionstart', begin);
    scene.addEventListener('exit-vr', () => { if(session) end(); else previewCamera(); });
    if(navigator.xr && navigator.xr.isSessionSupported) navigator.xr.isSessionSupported('immersive-ar').then(v=>{supported=v; if(ready) msg.textContent=v?'No app required. Use a flat, well-lit surface.':'Room AR is unavailable on this browser/device. The 3D preview and boarding pass still work.';updateButton();}).catch(()=>{supported=false; if(ready) msg.textContent='Room AR is unavailable on this device.';updateButton();});
  }
  const model = $('#model');
  function modelReady() { const obj=model.getObject3D('mesh'); if(!obj || ready) return; plane=obj.getObjectByName('Airliner'); clouds=obj.getObjectByName('Clouds'); ready=true; msg.textContent=supported?'No app required. Use a flat, well-lit surface.':'3D preview ready. Room AR requires a compatible WebXR browser.';updateButton(); }
  model.addEventListener('model-loaded',modelReady); model.addEventListener('model-error',()=>{msg.textContent='The airport model could not load. Check the asset files.';}); modelReady();
  if(scene.hasLoaded && scene.canvas) setup(); else scene.addEventListener('renderstart',setup,{once:true});
  room.onclick = () => { if(room.disabled) return; pending=true;updateButton(); try { Promise.resolve(scene.enterAR()).catch(e=>{console.error(e);pending=false;updateButton();msg.textContent='Could not start room AR. Check browser compatibility and permissions, or scan the boarding pass.';}); } catch(e){console.error(e);pending=false;updateButton();msg.textContent='Room AR is unavailable. Try Chrome on an ARCore-compatible Android phone.';} };
  $('#exit').onclick = () => { if(session) session.end().catch(console.error); };
  reset.onclick = resetPlacement;
  $('#share').onclick = async () => { try { if(navigator.share) await navigator.share({title:document.title,url:location.href}); else {await navigator.clipboard.writeText(location.href);msg.textContent='Link copied.';} } catch(e) {if(e.name!=='AbortError') msg.textContent='Share this page using your browser’s address bar.';} };
})();
