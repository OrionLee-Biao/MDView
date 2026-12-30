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
if (mermaidSrc) {
    // Give WebKit a frame to paint the text before parsing the diagram library.
    const script = document.createElement('script');
    script.src = mermaidSrc;
    script.onload = async () => {
        mermaid.initialize({
            startOnLoad: false, securityLevel: 'strict', theme: 'neutral',
            suppressErrorRendering: true,
        });
        const diagrams = document.querySelectorAll('article pre.mermaid');
        for (const [index, el] of diagrams.entries()) {
            const source = el.textContent;
            try {
                const {svg, bindFunctions} = await renderDiagram(`mdv-diagram-${index}`, source);
                el.innerHTML = svg;
                bindFunctions?.(el);
            } catch (error) {
                showDiagramError(el, source, error);
            }
        }
    };
    script.onerror = () => document.querySelectorAll('article pre.mermaid').forEach(el =>
        showDiagramError(el, el.textContent, new Error('无法加载本地 Mermaid 资源')));
    requestAnimationFrame(() => requestAnimationFrame(() => document.head.append(script)));
}
