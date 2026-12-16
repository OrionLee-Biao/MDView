document.querySelectorAll('pre button').forEach(btn=>btn.onclick=()=>{
 window.webkit.messageHandlers.copy.postMessage(btn.nextElementSibling.textContent);
 btn.textContent='已复制';setTimeout(()=>btn.textContent='复制',1400);
});
if(window.renderMathInElement) renderMathInElement(document.querySelector('article'),{ignoredClasses:['mermaid'],delimiters:[{left:'$$',right:'$$',display:true},{left:'$',right:'$',display:false}],throwOnError:false});
if(window.mermaid){mermaid.initialize({startOnLoad:false,securityLevel:'strict',theme:'neutral'});mermaid.run({querySelector:'.mermaid',suppressErrors:true})}
