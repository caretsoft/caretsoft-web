/* 칼렛소프트 블로그 댓글 (글 상세 페이지 하단)
 * #comments[data-slug] 안에 목록·작성 폼·비밀번호 삭제를 그린다.
 * API가 author·content를 HTML 이스케이프해서 주므로 innerHTML로 그린다. */
(() => {
  const root = document.getElementById("comments");
  if (!root) return;
  const slug = root.dataset.slug || "";
  const $ = (s) => root.querySelector(s);
  const list = $("#cmList");
  const countEl = $("#cmCount");
  const form = $("#cmForm");
  const authorEl = $("#cmAuthor");
  const pwEl = $("#cmPw");
  const contentEl = $("#cmContent");
  const hpEl = $("#cmHp");
  const msgEl = $("#cmMsg");
  const lenEl = $("#cmLen");
  const submitEl = $("#cmSubmit");

  function setMsg(text, kind) {
    msgEl.textContent = text || "";
    msgEl.className = "cm-msg" + (kind ? " " + kind : "");
  }
  function fmtDate(ms) {
    const d = new Date(Number(ms) + 9 * 3600e3);
    const p = (n) => String(n).padStart(2, "0");
    return `${d.getUTCFullYear()}.${p(d.getUTCMonth() + 1)}.${p(d.getUTCDate())} ${p(d.getUTCHours())}:${p(d.getUTCMinutes())}`;
  }

  function renderItem(x) {
    const el = document.createElement("article");
    el.className = "cm-item";
    el.dataset.id = String(Number(x.id));
    el.innerHTML =
      `<div class="cm-item-h"><b class="cm-author">${x.author}</b><span class="cm-date">${fmtDate(x.created_at)}</span>` +
      `<button type="button" class="cm-del">삭제</button></div>` +
      `<div class="cm-body">${x.content}</div>` +
      `<div class="cm-delbox" hidden><input type="password" maxlength="100" placeholder="비밀번호" aria-label="댓글 비밀번호">` +
      `<button type="button" class="cm-del-ok">확인</button><button type="button" class="cm-del-cancel">취소</button>` +
      `<span class="cm-del-msg"></span></div>`;

    const delBtn = el.querySelector(".cm-del");
    const box = el.querySelector(".cm-delbox");
    const pwIn = box.querySelector("input");
    const okBtn = el.querySelector(".cm-del-ok");
    const cancelBtn = el.querySelector(".cm-del-cancel");
    const errEl = el.querySelector(".cm-del-msg");

    delBtn.addEventListener("click", () => {
      box.hidden = false; delBtn.hidden = true; errEl.textContent = ""; pwIn.value = ""; pwIn.focus();
    });
    cancelBtn.addEventListener("click", () => { box.hidden = true; delBtn.hidden = false; });
    const del = async () => {
      const password = pwIn.value;
      if (password.length < 4) { errEl.textContent = "비밀번호는 4자 이상이에요."; pwIn.focus(); return; }
      okBtn.disabled = true; errEl.textContent = "";
      try {
        const r = await fetch("/api/blog/comments/delete", {
          method: "POST", headers: { "content-type": "application/json" },
          body: JSON.stringify({ id: Number(x.id), password }),
        });
        const j = await r.json().catch(() => ({}));
        if (!r.ok) throw new Error(j.error || "삭제하지 못했어요.");
        setMsg("댓글을 삭제했어요.", "ok");
        await load();
      } catch (e) {
        okBtn.disabled = false;
        errEl.textContent = e.message || "삭제하지 못했어요.";
      }
    };
    okBtn.addEventListener("click", del);
    pwIn.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); del(); } });
    return el;
  }

  async function load() {
    try {
      const r = await fetch("/api/blog/comments?slug=" + encodeURIComponent(slug));
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.error || "댓글을 불러오지 못했어요.");
      const items = Array.isArray(j.items) ? j.items : [];
      countEl.textContent = String(items.length);
      list.innerHTML = "";
      if (!items.length) {
        list.innerHTML = `<p class="cm-empty">아직 댓글이 없어요. 첫 댓글을 남겨 보세요.</p>`;
        return;
      }
      const frag = document.createDocumentFragment();
      items.forEach((x) => frag.appendChild(renderItem(x)));
      list.appendChild(frag);
    } catch (e) {
      list.innerHTML = `<p class="cm-empty">댓글을 불러오지 못했어요. 잠시 뒤 새로고침해 주세요.</p>`;
    }
  }

  contentEl.addEventListener("input", () => { lenEl.textContent = `${contentEl.value.length} / 1000`; });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const author = authorEl.value.trim();
    const password = pwEl.value;
    const content = contentEl.value.trim();
    if (author.length < 1 || author.length > 20) { setMsg("닉네임은 1~20자로 적어 주세요.", "err"); authorEl.focus(); return; }
    if (password.length < 4) { setMsg("비밀번호는 4자 이상으로 정해 주세요.", "err"); pwEl.focus(); return; }
    if (content.length < 1) { setMsg("댓글 내용을 적어 주세요.", "err"); contentEl.focus(); return; }
    if (content.length > 1000) { setMsg("댓글은 1000자 이하로 적어 주세요.", "err"); contentEl.focus(); return; }
    submitEl.disabled = true; setMsg("등록하는 중…", "");
    try {
      const r = await fetch("/api/blog/comments", {
        method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ slug, author, password, content, website: hpEl.value }),
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok) throw new Error(j.error || "댓글을 등록하지 못했어요.");
      contentEl.value = ""; pwEl.value = ""; lenEl.textContent = "0 / 1000";
      setMsg("댓글을 등록했어요.", "ok");
      await load();
    } catch (err) {
      setMsg(err.message || "댓글을 등록하지 못했어요.", "err");
    } finally {
      submitEl.disabled = false;
    }
  });

  load();
})();
