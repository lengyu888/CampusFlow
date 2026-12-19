// GSAP enhances existing content. Keyboard and touch actions live in site.js.
if (window.gsap && window.ScrollTrigger) {
  gsap.registerPlugin(ScrollTrigger)
  const media = gsap.matchMedia()
  media.add('(prefers-reduced-motion: no-preference)', () => {
    const intro = gsap.timeline({defaults:{ease:'power3.out', duration:.8}})
    intro.from('.mast .brand g rect', {
      scaleY:0, transformOrigin:'50% 50%', stagger:.08, duration:.44
    }).from('.intro > a, .intro h1 span, .intro p, .ctas',{
      y:22, opacity:0, stagger:.07
    },0).from('.devices',{y:40, scale:.94, opacity:0, duration:1.1},.08)
      .from('.intro h1 svg',{scaleX:0, transformOrigin:'left', duration:.55},.54)

    gsap.timeline({scrollTrigger:{trigger:'.hero',start:'top top',end:'bottom 15%',scrub:.4}})
      .to('.morning',{opacity:0, yPercent:12, ease:'none'},0)
      .to('.foreground',{xPercent:-12, yPercent:6, ease:'none'},0)

    gsap.timeline({scrollTrigger:{trigger:'#assistant',start:'top 66%',once:true}})
      .from('.assistant .lead',{opacity:0,y:12,duration:.5})
      .from('.sources span',{opacity:0,x:-9,duration:.35,stagger:.3})
    ScrollTrigger.create({
      trigger:'.study', start:'top 80%',end:'center 38%',
      onUpdate(self) { if (!manualFocus) displayFocus(self.progress) },
      onLeaveBack() { manualFocus = false; cancelAnimationFrame(replayFrame); displayFocus(0) }
    })
    const autoRoute = gsap.delayedCall(1.5, () => route(true)).pause()
    const stop = () => autoRoute.kill()
    $('#navigate').addEventListener('click',stop)
    ScrollTrigger.create({trigger:'#route', start:'center 65%',once:true,onEnter:()=>autoRoute.play()})

    const value = {percent:95}
    $('#percent').textContent = '95%'
    gsap.timeline({scrollTrigger:{trigger:'.trio',start:'top 78%',toggleActions:'play none none reset'}})
      .from('.trio .phone',{x:62,y:18,duration:.55})
      .from('.monitor',{scale:.92,opacity:.4,duration:.7},.15)
      .from('.browser',{x:-65,duration:.6},.27)
      .to('.trio path',{opacity:1,strokeDashoffset:-850,duration:1.6,ease:'power1.inOut'},.44)
      .from('.browser img:last-child',{opacity:0,duration:.5},1.4)
      .to(value,{percent:100,duration:.75,onUpdate:()=>{$('#percent').textContent=Math.round(value.percent)+'%'}},1.32)
    return () => {
      $('#navigate').removeEventListener('click',stop)
      $('#percent').textContent = '100%'
    }
  })
  media.add('(min-width:941px) and (min-height:680px) and (prefers-reduced-motion:no-preference)', () => {
    let last = 0
    // Pin only the desktop story. Recompute downstream sections on a breakpoint change.
    ScrollTrigger.create({
      trigger:'#assistant', start:'center 55%', pin:true, end:'+=90%', refreshPriority:1,
      onUpdate(self) {
        const index = Math.min(2, Math.floor(self.progress * 3))
        if (last !== index) showStep(last = index)
      }
    })
  })
  media.add('(hover:hover) and (pointer:fine) and (min-width:941px) and (prefers-reduced-motion:no-preference)', () => {
    const stage = $('.stage')
    const events = new AbortController()
    const tilt = gsap.quickTo('.devices','rotationY',{duration:.7,ease:'power2.out'})
    const lift = gsap.quickTo('.devices','rotationX',{duration:.7,ease:'power2.out'})
    stage.addEventListener('pointermove',e=>{
      const rect = stage.getBoundingClientRect()
      tilt(6*((e.clientX-rect.left)/rect.width-.5))
      lift(-5*((e.clientY-rect.top)/rect.height-.5))
    },{signal:events.signal})
    stage.addEventListener('pointerleave',()=>{tilt(0);lift(0)},{signal:events.signal})
    $('.ctas').querySelectorAll('a').forEach(button => {
      const move = gsap.quickTo(button,'x',{duration:.3})
      button.addEventListener('pointermove',event=>{
        const box = button.getBoundingClientRect()
        move((event.clientX-box.x-box.width/2)*.06)
      },{signal:events.signal})
      button.addEventListener('pointerleave',()=>move(0),{signal:events.signal})
    })
    return () => events.abort()
  })
  document.fonts.ready.then(()=>ScrollTrigger.refresh())
}
