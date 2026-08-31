content = open('c:/Users/SSAFY/Downloads/받아라_/frontend/src/views/AiScenarioDashboardView.vue', encoding='utf-8').read()

# 1. Add page-container after CrmLayout opening (before page-head)
old1 = '    <div class="page-head">\n      <div>\n        <h1>{{ scenario?.title'
new1 = '    <div class="page-container">\n    <div class="page-head">\n      <div>\n        <h1>{{ scenario?.title'
content = content.replace(old1, new1, 1)

# 2. Close page-container before </CrmLayout>
old2 = '    </div>\n  </CrmLayout>'
new2 = '    </div>\n    </div><!-- /page-container -->\n  </CrmLayout>'
# Replace only the last occurrence (closing tags)
idx = content.rfind(old2)
if idx != -1:
    content = content[:idx] + new2 + content[idx+len(old2):]

# 3. Fix page-head padding
content = content.replace('  padding: 18px 24px;\n  display: flex;\n  justify-content: space-between;\n  align-items: flex-start;',
                           '  padding: 18px 0;\n  display: flex;\n  justify-content: space-between;\n  align-items: flex-start;', 1)

# 4. Fix content padding
content = content.replace('.content { padding: 0 24px 40px;', '.content { padding: 0 0 40px;', 1)

# 5. Update panel/card/var-panel borders
content = content.replace('border: 1px solid var(--border);\n  border-radius: 12px;\n  overflow: hidden;\n}\n.var-panel-h',
                           'border: 1px solid rgba(255,255,255,0.12);\n  border-radius: 12px;\n  overflow: hidden;\n}\n.var-panel-h', 1)
content = content.replace('border: 1px solid var(--border);\n  border-radius: 12px;\n  overflow: hidden;\n}\n.panel-h',
                           'border: 1px solid rgba(255,255,255,0.12);\n  border-radius: 12px;\n  overflow: hidden;\n}\n.panel-h', 1)
content = content.replace('border: 1px solid var(--border);\n  border-radius: 10px;\n  padding: 12px;',
                           'border: 1px solid rgba(255,255,255,0.12);\n  border-radius: 10px;\n  padding: 12px;', 1)

open('c:/Users/SSAFY/Downloads/받아라_/frontend/src/views/AiScenarioDashboardView.vue', 'w', encoding='utf-8').write(content)
print('done')
