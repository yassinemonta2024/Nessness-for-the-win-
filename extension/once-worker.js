// Un canal par onglet P6. Seul le terminal P6 peut demander une lecture.
chrome.runtime.onConnect.addListener(tab=>{
  const sender=tab.sender
  if(tab.name!=="p6-once" || sender?.id!==chrome.runtime.id || sender.frameId!==0 ||
     !/^https:\/\/essths\.studrz\.com\/securite\/phrase-fantome\/?$/.test(sender.url)){
    tab.disconnect()
    return
  }
  const host=chrome.runtime.connectNative("com.nessness.p6.once")
  let phase="waiting"
  tab.onDisconnect.addListener(()=>host.disconnect())
  host.onDisconnect.addListener(()=>{
    void chrome.runtime.lastError
    tab.disconnect()
  })
  host.onMessage.addListener(message=>{
    if(phase==="waiting" && message.action==="read-once"){
      phase="ready"
      tab.postMessage({action:"read-once"})
    }
  })
  tab.onMessage.addListener(report=>{
    if(phase!=="ready") return
    phase="sent"
    host.postMessage(report)
  })
})
