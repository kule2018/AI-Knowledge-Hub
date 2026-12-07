from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.core.config import settings

router = APIRouter(prefix="/plugins", tags=["浏览器与 IDE 插件"])

BROWSER_PLUGIN = """/* Knowledge Hub 浏览器插件（演示版）
 * 用法：在浏览器控制台粘贴，或在书签 javAScript: 中执行。
 * 选中网页文字后按 Alt+K，即可向知识中台提问并浮层展示答案。
 */
(function () {
  const API = window.KH_API_BASE || location.origin + '/api/v1';
  const TOKEN_KEY = 'kh_token';
  async function ask(question) {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) { alert('请先在 Knowledge Hub 登录'); return; }
    const res = await fetch(API + '/rag/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token },
      body: JSON.stringify({ question })
    });
    if (!res.ok) throw new Error('请求失败：' + res.status);
    return res.json();
  }
  function show(answer, sources) {
    document.getElementById('kh-panel')?.remove();
    const box = document.createElement('div');
    box.id = 'kh-panel';
    box.style = 'position:fixed;right:20px;bottom:20px;width:380px;max-height:70vh;overflow:auto;' +
      'background:#fff;border:1px solid #e6eaf1;border-radius:12px;box-shadow:0 12px 40px rgba(0,0,0,.18);' +
      'padding:16px;z-index:99999;font:13px/1.7 -apple-system,Segoe UI,sans-serif;color:#1f2937';
    const title = document.createElement('div');
    title.textContent = 'Knowledge Hub 问答';
    title.style = 'font-weight:600;margin-bottom:10px';
    const body = document.createElement('div');
    body.style = 'white-space:pre-wrap';
    body.textContent = answer;
    const refs = document.createElement('div');
    refs.style = 'margin-top:12px;border-top:1px solid #e6eaf1;padding-top:10px;font-size:12px;color:#64748b';
    refs.textContent = '来源：' + sources.map(s => s.doc_name + (s.page_no ? ' 第' + s.page_no + '页' : '')).join('、');
    const close = document.createElement('button');
    close.textContent = '关闭';
    close.style = 'float:right;border:1px solid #e6eaf1;background:#fff;border-radius:6px;cursor:pointer';
    close.onclick = () => box.remove();
    box.append(close, title, body, refs);
    document.body.appendChild(box);
  }
  document.addEventListener('keydown', async (e) => {
    if (!e.altKey || e.key.toLowerCase() !== 'k') return;
    const text = String(window.getSelection() || '').trim();
    if (!text) return;
    e.preventDefault();
    try {
      const result = await ask(text);
      show(result.answer, result.sources || []);
    } catch (err) { alert(err.message); }
  });
  console.log('[Knowledge Hub] 插件已加载：选中文本后按 Alt+K');
})();
"""

IDE_PLUGIN = """{
  "name": "knowledge-hub",
  "displayName": "Knowledge Hub 企业知识检索",
  "version": "1.0.0",
  "publisher": "knowledge-hub",
  "description": "在 IDE 中检索企业知识库，选中代码或文档后快速问答",
  "engines": { "vscode": "^1.80.0" },
  "activationEvents": ["onCommand:kh.ask"],
  "contributes": {
    "commands": [{ "command": "kh.ask", "title": "Knowledge Hub：向知识库提问" }],
    "configuration": {
      "properties": {
        "kh.apiBase": { "type": "string", "default": "http://localhost:8000/api/v1" },
        "kh.token": { "type": "string", "default": "" }
      }
    }
  }
}
"""


@router.get("/browser.js", response_class=PlainTextResponse)
def browser_plugin(user: User = Depends(get_current_user)):
    return BROWSER_PLUGIN


@router.get("/vscode-manifest.json", response_class=PlainTextResponse)
def ide_plugin(user: User = Depends(get_current_user)):
    return IDE_PLUGIN


@router.get("/docs", response_class=PlainTextResponse)
def plugin_docs(user: User = Depends(get_current_user)):
    return (
        "# Knowledge Hub 插件使用说明\n\n"
        "1. 浏览器插件：打开「生态集成」页复制插件脚本，在任意网页控制台粘贴执行。"
        "选中文字后按 Alt+K 即可问答，答案会浮层展示并列出来源页码。\n\n"
        f"2. API 地址：{settings.API_PREFIX}（前端通过 /api/v1 代理访问）\n"
        "3. 认证：在本地存储 kh_token（登录后自动生成）。\n"
        "4. IDE 插件：下载 manifest 后可作为 VS Code 扩展起点，配置 kh.apiBase 与 kh.token。\n"
    )
