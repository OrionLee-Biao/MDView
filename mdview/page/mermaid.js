// Only reverse standalone edges with simple IDs or quoted rectangular nodes.
// A longer dash sequence can parse but silently lose the arrowhead.
function reverseLinks(source) {
    if (!/^\s*(?:flowchart|graph)\s+/i.test(source)) return source;
    const node = String.raw`[\w-]+(?:\["[^"\n]*"\])?`;
    const label = String.raw`\|(?:"[^"\n]*"|[^|"\n]+)\|`;
    const edge = new RegExp(String.raw`^([ \t]*)(${node})[ \t]+<--(${label})[ \t]+(${node})([ \t]*;?[ \t]*)$`, 'gm');
    return source.replace(edge, '$1$4 -->$3 $2$5');
}

async function renderDiagram(id, source) {
    try {
        return await mermaid.render(id, source);
    } catch (error) {
        const repaired = reverseLinks(source);
        if (repaired === source) throw error;
        return mermaid.render(`${id}-retry`, repaired);
    }
}

function showDiagramError(el, source, error) {
    const message = error.message || String(error);
    // Parser EOF errors can refer to synthetic lines beyond the source.
    const reported = Number(message.match(/line (\d+)/i)?.[1]);
    const line = Math.min(reported, source.trimEnd().split('\n').length);
    const details = document.createElement('details');
    const summary = document.createElement('summary');
    summary.textContent = `图表未能渲染${line ? `（图内第 ${line} 行）` : ''} · 查看原因和源码`;
    const code = document.createElement('code');
    code.textContent = source;
    details.append(summary, `\n${message}\n\n`, code);
    el.replaceChildren(details);
}

const mermaidSrc = document.currentScript.dataset.mermaidSrc;
let library;
function loadMermaid() {
    return new Promise((resolve, reject) => {
        const script = document.createElement('script');
        script.src = mermaidSrc;
        script.onload = resolve;
        script.onerror = () => reject(new Error('无法加载本地 Mermaid 资源'));
        document.head.append(script);
    }).then(() => mermaid.initialize({
        startOnLoad: false, securityLevel: 'strict', theme: 'neutral',
        suppressErrorRendering: true,
    }));
}

let nextDiagram = 0;
async function draw(el) {
    const source = el.textContent;
    try {
        library ??= loadMermaid();
        await library;
        const {svg, bindFunctions} = await renderDiagram(`mdv-diagram-${nextDiagram++}`, source);
        el.innerHTML = svg;
        bindFunctions?.(el);
    } catch (error) {
        showDiagramError(el, source, error);
    }
}

// Keep the source as a placeholder until the diagram is within scrolling range.
const observer = new IntersectionObserver(entries => {
    for (const {target, isIntersecting} of entries) {
        if (!isIntersecting) continue;
        observer.unobserve(target);
        draw(target);
    }
}, {rootMargin: '320px 0px'});
document.querySelectorAll('article pre.mermaid').forEach(el => observer.observe(el));
