"""Page generation checks that need neither WebKit nor a graphical session."""

import unittest

from mdview.rendering.renderer import render


class RendererTests(unittest.TestCase):
    def test_explicit_anchor_is_a_target_not_visible_markup(self):
        page = render('[跳转](#career-roadmap)\n\n---\n\n<a id="career-roadmap"></a>\n\n# Career Roadmap', 'auto', True)
        self.assertNotIn('&lt;a id=', page)
        self.assertEqual(page.count('id="career-roadmap"'), 1)
        self.assertIn('href="#career-roadmap"', page)
        self.assertIn('<h1 id="career-roadmap-1">', page)
        self.assertIn('href="#career-roadmap-1"', page)

    def test_anchor_examples_and_extra_attributes_stay_text(self):
        for source in ('`<a id="demo"></a>`', '```\n<a id="demo"></a>\n```',
                       '<a id="demo" onclick="alert()"></a>', '&lt;a id="demo"&gt;&lt;/a&gt;'):
            with self.subTest(source=source):
                self.assertIn('&lt;a id=', render(source, 'auto', False))

    def test_duplicate_headings_and_suffix_collisions(self):
        page = render('# 标题\n## 标题-1\n## 标题\n## 标题', 'auto', True)
        for key in ('标题', '标题-1', '标题-2', '标题-3'):
            self.assertEqual(page.count(f'id="{key}"'), 1)
            self.assertEqual(page.count(f'href="#{key}"'), 1)
        self.assertIn('<body class="sidebar">', page)

    def test_tasks_only_at_literal_list_item_start(self):
        page = render('- [x] **完成**\n\n  [ ] 说明\n\n- \\[x] 字面量\n\n- [ ] 待办', 'auto', False)
        self.assertIn('☑ <strong>完成</strong>', page)
        self.assertIn('[ ] 说明', page)
        self.assertIn('[x] 字面量', page)
        self.assertIn('☐ 待办', page)

    def test_plain_document_omits_optional_assets(self):
        page = render('- [x] A\n- [ ] B\n\n<script>test</script>', 'auto', True)
        self.assertIn('☑ A', page)
        self.assertIn('☐ B', page)
        self.assertIn('&lt;script&gt;test&lt;/script&gt;', page)
        self.assertNotIn('<body class="sidebar">', page)
        self.assertNotIn('.dark .highlight .k ', page)
        self.assertNotIn('katex.min.js', page)
        self.assertNotIn('mermaid.min.js', page)

    def test_fences_escape_raw_html_and_keep_copy_buttons(self):
        page = render('```\n<a>\n```\n\n```unknown-lang\n<b>\n```', 'dark', False)
        self.assertIn('&lt;a&gt;', page)
        self.assertIn('&lt;b&gt;', page)
        self.assertEqual(page.count('<button>复制</button>'), 2)

    def test_optional_libraries_loaded_once(self):
        page = render('$x$ and $y$\n\n```mermaid\ngraph LR\nA-->B\n```\n' * 2, 'auto', False)
        self.assertEqual(page.count('katex.min.js'), 1)
        self.assertEqual(page.count('mermaid.min.js'), 1)


if __name__ == '__main__':
    unittest.main()
