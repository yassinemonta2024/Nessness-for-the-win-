// Lecteur local, sans requête, stockage, navigation ou minuterie.
function readBulletin() {
  const fail = status => ({status})
  const normalize = text => text.normalize("NFC").replace(/\p{White_Space}+/gu," ").trim()
  function instant(text) {
    if (!text || !/^\d{4}-\d\d-\d\dT\d\d:\d\d(?::\d\d(?:\.\d{1,3})?)?(Z|[+-]\d\d:\d\d)$/.test(text)) return NaN
    if (new Date(text.slice(0,10)+"T00:00:00Z").toJSON()?.slice(0,10)!==text.slice(0,10)) return NaN
    return Date.parse(text)
  }
  // Un conteneur display:contents n'a pas de rectangle propre. Mesurer le texte.
  function renderedText(element, before=null) {
    const walker=document.createTreeWalker(element,NodeFilter.SHOW_TEXT | (before?NodeFilter.SHOW_ELEMENT:0))
    const range=document.createRange()
    const parts=[]
    for(let node=walker.nextNode();node;node=walker.nextNode()){
      if(node===before) break
      if(node.nodeType!==Node.TEXT_NODE) continue
      let parent=node.parentElement
      if(parent.matches("style,script,template,noscript,textarea")) continue
      if(getComputedStyle(parent).visibility!=="visible") continue
      while(parent!==element && getComputedStyle(parent).display==="contents") parent=parent.parentElement
      if(getComputedStyle(parent).display!=="contents" &&
         parent.checkVisibility?.({opacityProperty:true})===false) continue
      range.selectNodeContents(node)
      if([...range.getClientRects()].some(r=>r.width>0&&r.height>0)) parts.push(node.data)
    }
    // Deux lignes adjacentes peuvent n'avoir aucun espace dans le HTML.
    // Séparer les nœuds du préfixe temporel uniquement, jamais ceux de la phrase.
    return parts.join(before?" ":"")
  }
  if (location.origin!=="https://essths.studrz.com" ||
      location.pathname.replace(/\/$/,"")!=="/securite/phrase-fantome") return fail("OUT_OF_SCOPE")
  const roots=[...document.querySelectorAll("#sec-bulletin")]
  if (!roots.length) return fail("BULLETIN_MISSING")
  const visible=roots.filter(el=>renderedText(el).trim())
  if(visible.length>1) return fail("MULTIPLE_BULLETINS")
  const root=visible[0]||roots[0]
  if (root.getAttribute("aria-busy")==="true" || (!visible.length && !root.textContent.trim()))
    return fail("BULLETIN_NOT_READY")
  if (!visible.length) return fail("BULLETIN_HIDDEN")
  const capture=root.dataset.capture
  const observed=root.dataset.observed
  const round=capture
  const now=instant(observed)
  if (!capture || !Number.isFinite(now)) return fail("MISSING_OBSERVATION")
  const candidates=[]
  // Cartes sans balises time : exiger un libellé, un intervalle Tunis et un
  // unique élément de contenu distinct dans le même groupe.
  // Les transformations de typographie et de chiffres restent limitées aux métadonnées.
  const labelPattern=/^(?:bulletin officiel|official bulletin|démonstration|demonstration)\s*·\s*[^·]+·\s*[^·]+\s*·\s*[\p{L}\d_-]+$/iu
  function metadata(text){
    return normalize(text).replace(/[\u200e\u200f\u061c\u2066-\u2069]/gu,"").replace(/[•|]/gu,"·")
  }
  function revision(value,attribute=false){
    if(!value) return null
    const token=normalize(value.normalize("NFKC")).replace(/[\u200e\u200f\u061c\u2066-\u2069]/gu,"")
      .replace(/[٠-٩۰-۹]/gu,c=>String(c.charCodeAt(0)&15))
    if(attribute && /^\d+$/.test(token)) return token
    const fields=metadata(token).split("·")
    // Exclure la référence finale du bloc et reconnaître la révision par son préfixe.
    const choices=fields.length>=4?fields.slice(1,-1):fields
    const matches=choices.map(field=>field.trim().match(
      /^(?:v(?:ersion)?|r[ée]v(?:ision)?|[ée]dition)\.?\s*(?:n(?:o|°)\.?|#)?\s*[:#\-‐‑–—]?\s*(\d+)$/iu
    )?.[1]).filter(Boolean)
    return matches.length===1?matches[0]:null
  }
  // Une référence ARIA peut viser un frère du bloc, mais jamais hors du bulletin.
  const byId=new Map()
  for(const el of root.querySelectorAll("[id]")){
    byId.set(el.id,byId.has(el.id)?null:el)
  }
  function readLabels(block,content,card) {
    const ids=(block.getAttribute("aria-labelledby")||"").split(/\s+/).filter(Boolean)
    function resolve(id){
      const match=byId.get(id)
      if(match!==null) return match
      const local=[...block.querySelectorAll("[id]")].filter(el=>el.id===id)
      return local.length===1?local[0]:null
    }
    const referenced=ids.map(resolve).filter(el=>{
      if(!el || el===block || el.contains(block)) return false
      if(content.some(c=>c.contains(el)||el.contains(c))) return false
      for(let parent=el;parent!==root;parent=parent.parentElement){
        if(blocks.has(parent)&&parent!==block) return false
      }
      return true
    })
    const refTexts=referenced.map(el=>renderedText(el))
    const labelCheck={requested:ids.length,resolved:referenced.length,
      rendered:refTexts.filter(t=>normalize(t)).length,
      duplicate:ids.some(id=>byId.get(id)===null),
      contentNodes:content.length,visibleContent:content.some(el=>normalize(renderedText(el)).length>0)}
    const found=new Map()
    function add(text,via) {
      const line=metadata(text)
      if(labelPattern.test(line) && !found.has(line)) found.set(line,via)
    }
    if(card) add(card.label,"card")
    if(ids.length && ids.length===referenced.length) add(refTexts.join(" "),"aria-labelledby")
    add(block.getAttribute("aria-label")||"","aria-label")
    for(const el of block.querySelectorAll("b,strong,small,header,footer,figcaption,span,div,h2,h3,p,dt,legend,[id],[aria-label]")){
      if(content.some(c=>c===el || c.contains(el) || el.contains(c))) continue
      add(renderedText(el),"descendant")
      if(el.querySelector("time")){
        const before=[]
        for(const child of el.childNodes){
          if(child.nodeName==="TIME"||child.nodeName==="BR") break
          if(child.nodeType===1) before.push(renderedText(child))
          if(child.nodeType===3 && el.checkVisibility?.({opacityProperty:true,visibilityProperty:true})) before.push(child.data)
        }
        add(before.join(""),"before-time")
      }
      add(el.getAttribute("aria-label")||"","aria-label")
    }
    const heading=block.querySelector("small b,header,h2,h3,strong")
    const linkedLabel=ids.length===referenced.length?normalize(refTexts.join(" ")):""
    const fallback=linkedLabel || (heading&&!content.some(c=>c===heading||c.contains(heading)||heading.contains(c))?renderedText(heading):"")
    const label=found.keys().next().value||metadata(fallback)
    const signature=s=>s.split("·").map((part,i,fields)=>
      i>0&&i<fields.length-1&&revision(part)?"v"+revision(part):part.toLowerCase().trim()
    ).join("·")
    const blockKey=block.id.match(/^bloc-(.+)$/i)?.[1]
    const wrongBlock=blockKey && labelPattern.test(label) && label.split("·").at(-1).trim()!==blockKey
    return {label,via:found.get(label)||(linkedLabel?"aria-labelledby":label?"heading":"missing"),labelCheck,
      conflict:wrongBlock||(labelCheck.duplicate&&ids.length!==referenced.length)||new Set([...found.keys()].map(signature)).size>1,ref:referenced[0]?.id}
  }
  const dates=/^(\d{2})\/(\d{2})\/(\d{4}) (\d{2})h(\d{2})\s*[–—-]\s*(\d{2})\/(\d{2})\/(\d{4}) (\d{2})h(\d{2})\s*·\s*Tunis$/iu
  function tunis(parts,i) {
    const [day,month,year,hour,minute]=parts.slice(i,i+5)
    const iso=year+"-"+month+"-"+day+"T"+hour+":"+minute+":00+01:00"
    if (!Number.isFinite(instant(iso))) return null
    const local=new Intl.DateTimeFormat("fr-FR",{timeZone:"Africa/Tunis",day:"2-digit",month:"2-digit",
      year:"numeric",hour:"2-digit",minute:"2-digit",hourCycle:"h23"}).format(new Date(iso))
    return local===day+"/"+month+"/"+year+" "+hour+":"+minute?iso:null
  }
  const cards=new Map()
  for(const node of root.querySelectorAll("b,strong,small,span,div,header,footer,p")){
    if(!labelPattern.test(metadata(node.textContent))) continue
    const label=metadata(renderedText(node))
    if(!labelPattern.test(label)) continue
    let group=node.parentElement
    while(group && group!==root){
      const children=[...group.children]
      const other=children.filter(child=>!child.contains(node) && renderedText(child).trim())
      const interval=other.find(child=>dates.test(normalize(renderedText(child))))
      if(interval && other.length===2 && !group.querySelector("time[datetime]")){
        const match=normalize(renderedText(interval)).match(dates)
        cards.set(group,{label,content:other.find(child=>child!==interval),
          start:tunis(match,1),end:tunis(match,6)})
        break
      }
      group=group.parentElement
    }
  }
  // Remonter du libellé au plus petit conteneur réunissant texte et métadonnées.
  const blocks=new Set(cards.keys())
  for (const anchor of root.querySelectorAll("time[datetime],[data-from],[data-version],[aria-labelledby]")) {
    if([...cards.keys()].some(card=>card.contains(anchor))) continue
    let el=anchor
    while (el && el!==root && !el.querySelector("p,q,blockquote,strong[lang],[dir][lang]")) el=el.parentElement
    if (!el || el===root) return fail("UNRECOGNIZED_LAYOUT")
    while (!el.id && el.parentElement!==root && el.parentElement?.id) el=el.parentElement
    blocks.add(el)
  }
  if (!blocks.size) return fail("UNRECOGNIZED_LAYOUT")
  for (const block of blocks) {
    const card=cards.get(block)
    const meta=block.hasAttribute("data-source")?block:block.querySelector("[data-source]")||block
    const times=[...block.querySelectorAll("time[datetime]")]
    // L'ordre seul ne permet pas d'attribuer une troisième date à la publication.
    const publications=times.filter(t=>{
      if(t.matches("[itemprop~=datePublished],[data-published]")) return true
      const marker=/(?:^|[·\s])(?:publi[ée]e?(?:\s+le)?|(?:date de )?publication|published(?:\s+on)?)\s*:?$/iu
      if(marker.test(metadata(t.getAttribute("aria-label")||"").split(/\d/,1)[0].trim())) return true
      if(times.length<3 && !(meta.dataset.from && meta.dataset.until) && !(block.dataset.start && block.dataset.end)) return false
      const inside=metadata(renderedText(t))
      if(marker.test(inside.split(/\d/,1)[0].trim())) return true
      // Commencer par la ligne locale. Ne pas dépendre de l'ordre des trois dates.
      for(let line=t.parentElement;line;line=line.parentElement){
        const prefix=metadata(renderedText(line,t))
        if(marker.test(prefix)) return true
        if(line===block) break
      }
      return false
    })
    const interval=times.filter(t=>!publications.includes(t))
    const start=meta.dataset.from??block.dataset.start??interval[0]?.getAttribute("datetime")??card?.start
    const end=meta.dataset.until??block.dataset.end??interval[1]?.getAttribute("datetime")??card?.end
    const publicationDates=publications.map(t=>t.dateTime)
    for(const el of [block,...block.querySelectorAll("[data-published],[itemprop~=datePublished][content]")]){
      if(el.hasAttribute("data-published") && !(publications.includes(el) && el.dataset.published===""))
        publicationDates.push(el.dataset.published)
      if(el.matches("[itemprop~=datePublished][content]")) publicationDates.push(el.getAttribute("content"))
    }
    const published=publicationDates[0]??null
    const from=instant(start), until=instant(end), issued=instant(published)
    const selector="p,q,blockquote,strong[lang],[dir][lang]"
    const possible=card?[card.content]:[...block.querySelectorAll(selector)].filter(el=>{
      for(let p=el.parentElement;p&&p!==block;p=p.parentElement)
        if(p.matches(selector+",aside,header,footer,small,figcaption")) return false
      return true
    })
    const content=possible.filter(el=>!(possible.length>1 && el.matches("p") &&
      (el.id && (block.getAttribute("aria-labelledby")||"").split(/\s+/).includes(el.id) ||
       el.querySelector("time[datetime]") ||
       el.querySelector("b,strong") && labelPattern.test(metadata(renderedText(el))))))
    const {label,via,conflict,ref,labelCheck}=readLabels(block,content,card)
    const printed=revision(label)
    const versions=[printed,revision(meta.dataset.version,true),revision(block.dataset.version,true)].filter(Boolean)
    const version=versions[0]||null
    const source=block.id||ref||(labelPattern.test(label)?label.split("·").at(-1).trim():null)
    const entry={source,version,label,labelSource:via,start,end,published,publicationFallback:published===null}
    const official=/^(bulletin officiel|official bulletin)(?:\s|·|$)/iu.test(label)
    const demo=/(?:démonstration|demonstration|exemple|example|\bdemo\b)/iu.test(label)
    const origin=meta.dataset.source
    const contradictory=conflict || (origin==="official"&&demo) || (origin==="example"&&official) ||
      (meta!==block && block.dataset.status && meta.dataset.status && block.dataset.status!==meta.dataset.status)
    const inconsistentDates=publicationDates.some(value=>value!==published && instant(value)!==issued) ||
      (card && (instant(card.start)!==from || instant(card.end)!==until)) ||
      (interval.length===2 && (instant(interval[0].dateTime)!==from||instant(interval[1].dateTime)!==until))
    let reason="UNKNOWN"
    if (!contradictory && (origin==="example" || demo)) reason="DEMO"
    else if (!contradictory && (meta.dataset.status==="archive" || /\barchives?\b|\barchived\b/iu.test(label))) reason="ARCHIVE"
    else if (inconsistentDates || interval.length>2 || from>=until) entry.issue="CONFLICTING_DATES"
    else if (now>=until) reason="EXPIRED"
    else if (now<from) reason="NOT_STARTED"
    else if (issued>now) reason="UNPUBLISHED"
    else if (![from,until].every(Number.isFinite) || (published!==null && !Number.isFinite(issued))) entry.issue="INVALID_DATES"
    else if (contradictory || new Set(versions).size>1) entry.issue="CONFLICTING_METADATA"
    else if (origin ? origin!=="official" : !official) entry.issue="UNCONFIRMED_SOURCE"
    else if (content.length!==1||content[0].querySelector("time,script,style,small,template,form")) entry.issue="UNRESOLVED_CONTENT"
    else {
      const phrase=normalize(renderedText(content[0]))
      if(!phrase) entry.issue="EMPTY_CONTENT"
      else if(!source || !version){
        entry.issue=!source?"MISSING_REFERENCE":"MISSING_VERSION"
        entry.preview=phrase
      } else {
        entry.phrase=phrase
        reason="ELIGIBLE"
      }
    }
    if(entry.issue==="CONFLICTING_DATES"){
      entry.dateCheck={interval:interval.map(t=>t.dateTime),publication:publicationDates}
      if(official && !contradictory && !demo && content.length===1 &&
         !content[0].querySelector("time,script,style,small,template,form"))
        entry.preview=normalize(renderedText(content[0]))
    }
    if(!label || reason==="UNKNOWN") entry.labelCheck=labelCheck
    candidates.push({...entry,reason})
  }
  if (!root.isConnected || root.id!=="sec-bulletin" ||
      root.dataset.capture!==capture || root.dataset.observed!==observed) return fail("ROUND_CHANGED")
  return {mode:"live",round,round_source:"data-capture",observed,candidates}
}
