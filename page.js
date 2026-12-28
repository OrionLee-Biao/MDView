const prefersDark = matchMedia('(prefers-color-scheme: dark)');

function syncPaper() {
    const paper = getComputedStyle(document.body).backgroundColor;
    window.webkit?.messageHandlers?.paper?.postMessage(paper);
}

function cycleTheme() {
    const root = document.documentElement;
    const dark = root.classList.contains('dark') ||
        (root.classList.contains('auto') && prefersDark.matches);
    root.className = dark ? 'light' : 'dark';
    syncPaper();
    return root.className;
}

syncPaper();
prefersDark.addEventListener('change', syncPaper);

document.querySelector('article').addEventListener('click', event => {
    const button = event.target.closest('pre.highlight > button');
    if (!button) return;
    window.webkit.messageHandlers.copy.postMessage(button.nextElementSibling.textContent);
    button.textContent = '已复制';
    setTimeout(() => { button.textContent = '复制'; }, 1400);
});

if (window.katex) {
    document.querySelectorAll('article .math-inline, article .math-display').forEach(el => {
        katex.render(el.textContent, el, {
            displayMode: el.classList.contains('math-display'),
            throwOnError: false,
        });
    });
}

const mermaidSrc = document.currentScript.dataset.mermaidSrc;
if (mermaidSrc) {
    // Give WebKit a frame to paint the text before parsing the diagram library.
    const script = document.createElement('script');
    script.src = mermaidSrc;
    script.onload = () => {
        mermaid.initialize({startOnLoad: false, securityLevel: 'strict', theme: 'neutral'});
        mermaid.run({querySelector: '.mermaid', suppressErrors: true});
    };
    requestAnimationFrame(() => requestAnimationFrame(() => document.head.append(script)));
}
