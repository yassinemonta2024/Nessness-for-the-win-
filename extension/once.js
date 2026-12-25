// Aucun accès au DOM avant la demande du terminal. Une seule réponse par lancement.
;(()=>{
  const port=chrome.runtime.connect({name:"p6-once"})
  let started=false, timer, deadline, previous
  function stop(){
    clearInterval(timer)
    clearTimeout(deadline)
  }
  function finish(data){
    stop()
    port.postMessage(data)
  }
  function check(){
    if(!/^https:\/\/essths\.studrz\.com\/securite\/phrase-fantome\/?$/.test(location.href)){
      stop()
      port.disconnect()
      return
    }
    const last=previous
    previous=undefined
    if(document.visibilityState!=="visible") return
    const root=document.querySelector("#sec-bulletin")
    if(!root || root.getAttribute("aria-busy")==="true") return
    const {mode,round,round_source,observed,candidates}=readBulletin()
    // La liste repliée peut encore exposer les dates des autres blocs.
    if(!candidates || candidates.length<2 ||
       candidates.some(c=>c.labelCheck && !c.labelCheck.visibleContent)) return
    // Attendre deux rendus concordants pour ne pas valider une liste partielle.
    previous=JSON.stringify([round,observed,candidates])
    if(last!==previous) return
    finish({mode,round,round_source,observed,candidates})
  }
  port.onDisconnect.addListener(stop)
  window.addEventListener("pagehide",()=>{stop();port.disconnect()},{once:true})
  port.onMessage.addListener(msg=>{
    if(started || msg.action!=="read-once") return
    started=true
    deadline=setTimeout(()=>finish({status:"BULLETIN_NOT_READY"}),300000)
    timer=setInterval(check,400)
    check()
  })
})()
