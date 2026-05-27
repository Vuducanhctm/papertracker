// ===== CONFIG =====
const API = '';
let token = '';
let currentUser = null;
let currentPage = 'papers';
let topics = [];
let activeTopicId = null;

function getToken() {
  if (!token) {
    try { token = sessionStorage.getItem('pt_token') || ''; } catch(e) {}
    if (!token) { try { token = localStorage.getItem('pt_token') || ''; } catch(e) {} }
  }
  return token;
}

function setToken(t) {
  token = t;
  try { localStorage.setItem('pt_token', t); } catch(e) {}
  try { sessionStorage.setItem('pt_token', t); } catch(e) {}
}

function clearToken() {
  token = '';
  try { localStorage.removeItem('pt_token'); } catch(e) {}
  try { sessionStorage.removeItem('pt_token'); } catch(e) {}
}

// ===== API HELPER =====
async function api(method, path, body = null) {
  const opts = {
    method,
    headers: { 'Content-Type': 'application/json' },
  };
  const t = getToken();
  if (t) opts.headers['Authorization'] = `Bearer ${t}`;
  if (body) opts.body = JSON.stringify(body);
  const res = await fetch(API + path, opts);
  const data = await res.json();
  if (!res.ok) throw new Error(data.detail || 'Lỗi không xác định');
  return data;
}

// ===== TOAST =====
function toast(msg, type = 'success') {
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  el.textContent = msg;
  document.body.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

// ===== AUTH =====
async function login(email, password) {
  try {
    const data = await api('POST', '/api/auth/login', { email, password });
    setToken(data.access_token);
    await initApp();
  } catch (e) {
    toast(e.message, 'error');
  }
}

async function register(email, password, fullName) {
  try {
    const data = await api('POST', '/api/auth/register', { email, password, full_name: fullName });
    setToken(data.access_token);
    await initApp();
  } catch (e) {
    toast(e.message, 'error');
  }
}

function logout() {
  clearToken();
  currentUser = null;
  showAuthPage();
}

// ===== INIT =====
async function initApp() {
  try {
    currentUser = await api('GET', '/api/auth/me');
    showMainApp();
    await loadTopics();
    navigateTo('papers');
  } catch (e) {
    clearToken();
    showAuthPage();
  }
}

// ===== PAGES =====
function showAuthPage() {
  document.getElementById('auth-page').classList.remove('hidden');
  document.getElementById('main-app').classList.add('hidden');
}

function showMainApp() {
  document.getElementById('auth-page').classList.add('hidden');
  document.getElementById('main-app').classList.remove('hidden');
  const av = document.getElementById('user-avatar');
  const name = document.getElementById('user-name');
  av.textContent = (currentUser.full_name || currentUser.email)[0].toUpperCase();
  name.textContent = currentUser.full_name || currentUser.email;
  loadNotifications();
}

function navigateTo(page) {
  currentPage = page;
  document.querySelectorAll('.menu-item').forEach(el => {
    el.classList.toggle('active', el.dataset.page === page);
  });
  const content = document.getElementById('content');
  if (page === 'papers') renderPapersPage(content);
  else if (page === 'topics') renderTopicsPage(content);
  else if (page === 'favorites') renderFavoritesPage(content);
  else if (page === 'stats') renderStatsPage(content);
}

// ===== TOPICS =====
async function loadTopics() {
  topics = await api('GET', '/api/topics');
  renderSidebarTopics();
}

function renderSidebarTopics() {
  const container = document.getElementById('sidebar-topics');
  container.innerHTML = '';
  topics.forEach(t => {
    const btn = document.createElement('button');
    btn.className = `menu-item ${activeTopicId === t.id ? 'active' : ''}`;
    btn.dataset.page = 'papers';
    btn.innerHTML = `<span class="icon">📌</span><span>${t.name}</span>`;
    btn.onclick = () => {
      activeTopicId = t.id;
      navigateTo('papers');
    };
    container.appendChild(btn);
  });
}

async function renderTopicsPage(container) {
  container.innerHTML = `
    <div class="section-header">
      <h2 class="section-title">Chủ đề theo dõi</h2>
      <button class="btn btn-primary btn-sm" onclick="showTopicModal()">+ Thêm chủ đề</button>
    </div>
    <div id="topics-list"></div>
  `;
  renderTopicsList();
}

function renderTopicsList() {
  const list = document.getElementById('topics-list');
  if (!list) return;
  if (topics.length === 0) {
    list.innerHTML = `<div class="empty-state"><div class="icon">📭</div><p>Chưa có chủ đề nào. Thêm chủ đề để bắt đầu!</p></div>`;
    return;
  }
  list.innerHTML = topics.map(t => `
    <div class="topic-item">
      <div class="topic-info">
        <h4>${t.name}</h4>
        <p>🔑 ${t.keywords}</p>
      </div>
      <div class="topic-actions">
        <button class="btn btn-outline btn-sm" onclick="showTopicModal(${t.id})">Sửa</button>
        <button class="btn btn-danger btn-sm" onclick="deleteTopic(${t.id})">Xóa</button>
      </div>
    </div>
  `).join('');
}

function showTopicModal(topicId = null) {
  const topic = topicId ? topics.find(t => t.id === topicId) : null;
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.innerHTML = `
    <div class="modal">
      <h3>${topic ? 'Sửa chủ đề' : 'Thêm chủ đề mới'}</h3>
      <div class="form-group">
        <label>Tên chủ đề</label>
        <input id="m-name" type="text" value="${topic?.name || ''}" placeholder="VD: Machine Learning">
      </div>
      <div class="form-group">
        <label>Từ khóa (cách nhau bằng dấu phẩy)</label>
        <input id="m-kw" type="text" value="${topic?.keywords || ''}" placeholder="VD: machine learning, neural network, deep learning">
      </div>
      <div class="modal-actions">
        <button class="btn btn-outline" onclick="this.closest('.modal-overlay').remove()">Hủy</button>
        <button class="btn btn-primary" onclick="saveTopic(${topicId || 'null'}, this)">Lưu</button>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);
  overlay.addEventListener('click', e => { if (e.target === overlay) overlay.remove(); });
}

async function saveTopic(topicId, btn) {
  const name = document.getElementById('m-name').value.trim();
  const keywords = document.getElementById('m-kw').value.trim();
  if (!name || !keywords) { toast('Vui lòng điền đầy đủ thông tin', 'error'); return; }

  btn.textContent = 'Đang lưu...';
  btn.disabled = true;
  try {
    if (topicId) {
      await api('PUT', `/api/topics/${topicId}`, { name, keywords });
      toast('Đã cập nhật chủ đề!');
    } else {
      toast('Đang thêm chủ đề và lấy paper (có thể mất 30-60 giây)...');
      await api('POST', '/api/topics', { name, keywords });
      toast('Đã thêm chủ đề và lấy paper mới!');
    }
    document.querySelector('.modal-overlay')?.remove();
    await loadTopics();
    if (currentPage === 'topics') renderTopicsList();
  } catch (e) {
    toast(e.message, 'error');
    btn.textContent = 'Lưu';
    btn.disabled = false;
  }
}

async function deleteTopic(topicId) {
  if (!confirm('Bạn có chắc muốn xóa chủ đề này?')) return;
  try {
    await api('DELETE', `/api/topics/${topicId}`);
    toast('Đã xóa chủ đề');
    if (activeTopicId === topicId) activeTopicId = null;
    await loadTopics();
    if (currentPage === 'topics') renderTopicsList();
  } catch (e) {
    toast(e.message, 'error');
  }
}

// ===== PAPERS =====
let searchKeyword = '';
async function renderPapersPage(container) {
  container.innerHTML = `
    <div class="section-header">
      <h2 class="section-title">${activeTopicId ? topics.find(t=>t.id===activeTopicId)?.name || 'Papers' : 'Tất cả Paper'}</h2>
      <button class="btn btn-outline btn-sm" onclick="manualFetch()">🔄 Cập nhật mới</button>
    </div>
    <div class="search-bar">
      <input id="search-input" type="text" placeholder="🔍 Tìm kiếm paper..." value="${searchKeyword}">
      <button class="btn btn-primary" onclick="doSearch()">Tìm</button>
    </div>
    <div class="filter-row">
      <button class="filter-btn ${!activeTopicId ? 'active' : ''}" onclick="setFilter(null)">Tất cả</button>
      ${topics.map(t => `<button class="filter-btn ${activeTopicId===t.id?'active':''}" onclick="setFilter(${t.id})">${t.name}</button>`).join('')}
    </div>
    <div id="papers-list"><div class="loading"><div class="spinner"></div></div></div>
  `;
  document.getElementById('search-input').addEventListener('keydown', e => { if (e.key === 'Enter') doSearch(); });
  await loadPapers();
}

function setFilter(topicId) {
  activeTopicId = topicId;
  navigateTo('papers');
}

function doSearch() {
  searchKeyword = document.getElementById('search-input')?.value || '';
  loadPapers();
}

async function loadPapers() {
  const list = document.getElementById('papers-list');
  if (!list) return;
  list.innerHTML = '<div class="loading"><div class="spinner"></div></div>';

  try {
    let url = '/api/papers?limit=30';
    if (activeTopicId) url += `&topic_id=${activeTopicId}`;
    if (searchKeyword) url += `&keyword=${encodeURIComponent(searchKeyword)}`;
    const papers = await api('GET', url);
    renderPapersList(papers, list);
  } catch (e) {
    list.innerHTML = `<div class="empty-state"><p>${e.message}</p></div>`;
  }
}

function renderPapersList(papers, container) {
  if (papers.length === 0) {
    container.innerHTML = `<div class="empty-state"><div class="icon">🔬</div><p>Chưa có paper nào. Hãy thêm chủ đề để bắt đầu!</p></div>`;
    return;
  }
  container.innerHTML = papers.map(p => paperCard(p)).join('');
}

function paperCard(p) {
  const topic = topics.find(t => t.id === p.topic_id);
  return `
    <div class="card" id="paper-${p.id}">
      <div class="card-title">
        <a href="${p.url}" target="_blank" rel="noopener">${p.title}</a>
      </div>
      <div class="card-meta">
        <span>👤 ${p.authors.split(',').slice(0,3).join(', ')}${p.authors.split(',').length>3?' et al.':''}</span>
        <span>📅 ${p.published_date || 'N/A'}</span>
        ${topic ? `<span class="topic-badge">${topic.name}</span>` : ''}
      </div>
      ${p.summary ? `<div class="card-summary">✨ <strong>Tóm tắt AI:</strong> ${p.summary}</div>` : ''}
      <div class="card-actions">
        <button class="fav-btn ${p.is_favorite ? 'active' : ''}" onclick="toggleFav(${p.id}, this)" title="${p.is_favorite ? 'Bỏ yêu thích' : 'Thêm yêu thích'}">
          ${p.is_favorite ? '❤️' : '🤍'}
        </button>
        <button class="btn btn-sm btn-outline" onclick="toggleAbstract(${p.id})">Xem abstract</button>
        <button class="btn btn-sm btn-outline" onclick="showPaperDetail(${p.id}, '${p.title.replace(/'/g, '')}')">⭐ Chi tiết AI</button>
        <a class="btn btn-sm btn-outline" href="${p.url}" target="_blank" rel="noopener">Xem paper ↗</a>
      </div>
      <div id="abstract-${p.id}" class="hidden" style="margin-top:12px;">
        <div class="card-abstract">${p.abstract || 'Không có abstract.'}</div>
      </div>
    </div>
  `;
}

function toggleAbstract(paperId) {
  const el = document.getElementById(`abstract-${paperId}`);
  el?.classList.toggle('hidden');
}

async function toggleFav(paperId, btn) {
  try {
    const res = await api('POST', '/api/favorites/toggle', { paper_id: paperId });
    const isFav = res.message.includes('thêm');
    btn.textContent = isFav ? '❤️' : '🤍';
    btn.classList.toggle('active', isFav);
    toast(res.message);
  } catch (e) {
    toast(e.message, 'error');
  }
}

async function manualFetch() {
  toast('Đang lấy paper mới...');
  try {
    const res = await api('POST', '/api/papers/fetch');
    toast(res.message);
    await loadPapers();
  } catch (e) {
    toast(e.message, 'error');
  }
}

// ===== FAVORITES =====
async function renderFavoritesPage(container) {
  container.innerHTML = `
    <div class="section-header"><h2 class="section-title">❤️ Yêu thích</h2></div>
    <div class="loading"><div class="spinner"></div></div>
  `;
  try {
    const papers = await api('GET', '/api/favorites');
    const list = document.createElement('div');
    renderPapersList(papers, list);
    container.innerHTML = `<div class="section-header"><h2 class="section-title">❤️ Yêu thích</h2></div>`;
    container.appendChild(list);
  } catch (e) {
    toast(e.message, 'error');
  }
}

// ===== STATS =====
async function renderStatsPage(container) {
  container.innerHTML = `<div class="loading"><div class="spinner"></div></div>`;
  try {
    const [stats, suggestions] = await Promise.all([
      api('GET', '/api/stats'),
      api('GET', '/api/suggestions'),
    ]);
    container.innerHTML = `
      <div class="section-header"><h2 class="section-title">📊 Thống kê</h2></div>
      <div class="stats-grid">
        <div class="stat-card"><div class="stat-number">${stats.total_topics}</div><div class="stat-label">Chủ đề theo dõi</div></div>
        <div class="stat-card"><div class="stat-number">${stats.total_papers}</div><div class="stat-label">Paper đã lưu</div></div>
        <div class="stat-card"><div class="stat-number">${stats.total_favorites}</div><div class="stat-label">Paper yêu thích</div></div>
      </div>
      <div class="card">
        <h3 style="margin-bottom:14px;">Paper theo chủ đề</h3>
        ${stats.papers_by_topic.map(t => `
          <div style="display:flex;justify-content:space-between;align-items:center;padding:10px 0;border-bottom:1px solid var(--border);">
            <span>${t.name}</span>
            <span class="badge">${t.count} paper</span>
          </div>
        `).join('')}
      </div>
      ${suggestions.suggestions?.length ? `
        <div class="card">
          <h3>🤖 AI gợi ý từ khóa mới</h3>
          <p style="color:var(--text2);font-size:13px;margin:8px 0;">Dựa trên chủ đề bạn đang theo dõi:</p>
          <div class="suggestion-chips">
            ${suggestions.suggestions.map(s => `<span class="chip" onclick="addSuggestedTopic('${s}')">${s}</span>`).join('')}
          </div>
        </div>
      ` : ''}
    `;
  } catch (e) {
    toast(e.message, 'error');
  }
}

function addSuggestedTopic(keyword) {
  navigateTo('topics');
  setTimeout(() => {
    showTopicModal();
    setTimeout(() => {
      document.getElementById('m-name').value = keyword;
      document.getElementById('m-kw').value = keyword;
    }, 100);
  }, 100);
}

// ===== AUTH PAGE RENDER =====
function renderAuthPage() {
  const page = document.getElementById('auth-page');
  page.innerHTML = `
    <div class="auth-box">
      <div class="logo" style="font-size:22px;">📄 Paper<span>Tracker</span></div>
      <div style="margin-bottom:20px;margin-top:6px;"><div style="font-size:13px;font-weight:700;color:var(--accent);letter-spacing:1.5px;text-transform:uppercase;">ĐỒ ÁN CUỐI KỲ</div><div style="font-size:12px;color:var(--accent2);letter-spacing:0.5px;margin-top:3px;">MSSV: 24880204</div></div>
      <div class="auth-tab">
        <button id="tab-login" class="active" onclick="switchTab('login')">Đăng nhập</button>
        <button id="tab-register" onclick="switchTab('register')">Đăng ký</button>
      </div>
      <div id="login-form">
        <div class="form-group"><label>Email</label><input id="l-email" type="email" placeholder="you@example.com"></div>
        <div class="form-group"><label>Mật khẩu</label><input id="l-pass" type="password" placeholder="••••••••"></div>
        <button class="btn btn-primary btn-block" onclick="doLogin()">Đăng nhập</button>
      </div>
      <div id="register-form" class="hidden">
        <div class="form-group"><label>Họ tên</label><input id="r-name" type="text" placeholder="Nguyễn Văn A"></div>
        <div class="form-group"><label>Email</label><input id="r-email" type="email" placeholder="you@example.com"></div>
        <div class="form-group"><label>Mật khẩu</label><input id="r-pass" type="password" placeholder="Tối thiểu 6 ký tự"></div>
        <button class="btn btn-primary btn-block" onclick="doRegister()">Đăng ký</button>
      </div>
    </div>
  `;
  page.addEventListener('keydown', e => {
    if (e.key === 'Enter') {
      const tab = document.getElementById('tab-login').classList.contains('active') ? 'login' : 'register';
      tab === 'login' ? doLogin() : doRegister();
    }
  });
}

function switchTab(tab) {
  document.getElementById('login-form').classList.toggle('hidden', tab !== 'login');
  document.getElementById('register-form').classList.toggle('hidden', tab !== 'register');
  document.getElementById('tab-login').classList.toggle('active', tab === 'login');
  document.getElementById('tab-register').classList.toggle('active', tab === 'register');
}

function doLogin() { login(document.getElementById('l-email').value, document.getElementById('l-pass').value); }
function doRegister() { register(document.getElementById('r-email').value, document.getElementById('r-pass').value, document.getElementById('r-name').value); }

// ===== BOOT =====
window.addEventListener('DOMContentLoaded', () => {
  renderAuthPage();
  const savedToken = getToken();
  if (savedToken) initApp();
  else showAuthPage();
});

// ===========================
// NÂNG CAO: THÔNG BÁO
// ===========================
let notificationCount = 0;

async function loadNotifications() {
  try {
    const data = await api('GET', '/api/notifications');
    notificationCount = data.count;
    updateNotificationBadge(data.count);
    return data.notifications;
  } catch (e) {
    return [];
  }
}

function updateNotificationBadge(count) {
  const badge = document.getElementById('notif-badge');
  if (badge) {
    badge.textContent = count;
    badge.classList.toggle('hidden', count === 0);
  }
}

async function showNotificationPanel() {
  const notifications = await loadNotifications();
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.innerHTML = `
    <div class="modal" style="width:560px;max-height:80vh;overflow-y:auto;">
      <h3>🔔 Thông báo paper mới (24h qua)</h3>
      ${notifications.length === 0
        ? '<div class="empty-state"><div class="icon">🔕</div><p>Không có paper mới trong 24 giờ qua</p></div>'
        : notifications.map(n => `
          <div style="padding:14px 0;border-bottom:1px solid var(--border);">
            <div style="font-size:12px;color:var(--text2);margin-bottom:4px;">
              📌 ${n.topic_name} · ${n.created_at?.slice(0,16) || ''}
            </div>
            <a href="${n.url}" target="_blank" style="color:var(--accent2);font-size:14px;font-weight:600;text-decoration:none;">
              ${n.title}
            </a>
          </div>
        `).join('')}
      <div class="modal-actions">
        <button class="btn btn-outline" onclick="this.closest('.modal-overlay').remove()">Đóng</button>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);
  overlay.addEventListener('click', e => { if (e.target === overlay) overlay.remove(); });
}

// ===========================
// NÂNG CAO: CHẤM ĐIỂM & TRÙNG
// ===========================
async function showPaperDetail(paperId, paperTitle) {
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay';
  overlay.id = 'detail-modal';
  overlay.innerHTML = `
    <div class="modal" style="width:620px;max-height:85vh;overflow-y:auto;">
      <h3 style="font-size:15px;margin-bottom:16px;">${paperTitle}</h3>
      <div style="display:flex;gap:10px;margin-bottom:20px;">
        <button class="btn btn-primary btn-sm" onclick="loadPaperScore(${paperId})">⭐ Chấm điểm AI</button>
        <button class="btn btn-outline btn-sm" onclick="loadSimilarPapers(${paperId})">🔍 Paper tương tự</button>
      </div>
      <div id="detail-content">
        <div style="color:var(--text2);font-size:13px;">Chọn chức năng bên trên để xem kết quả</div>
      </div>
      <div class="modal-actions" style="margin-top:20px;">
        <button class="btn btn-outline" onclick="this.closest('.modal-overlay').remove()">Đóng</button>
      </div>
    </div>
  `;
  document.body.appendChild(overlay);
  overlay.addEventListener('click', e => { if (e.target === overlay) overlay.remove(); });
}

async function loadPaperScore(paperId) {
  const content = document.getElementById('detail-content');
  content.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
  try {
    const result = await api('GET', `/api/papers/${paperId}/score`);
    const score = result.score || 5;
    const stars = '⭐'.repeat(Math.round(score / 2));
    const color = score >= 8 ? '#4ecdc4' : score >= 6 ? '#ffd700' : '#ff6b6b';
    content.innerHTML = `
      <div style="background:var(--bg3);border-radius:10px;padding:20px;text-align:center;">
        <div style="font-size:48px;font-weight:700;color:${color};">${score}<span style="font-size:20px;">/10</span></div>
        <div style="font-size:20px;margin:8px 0;">${stars}</div>
        <div style="font-size:13px;color:var(--text2);margin-top:12px;line-height:1.6;">${result.reason}</div>
        ${result.tags?.length ? `
          <div style="margin-top:12px;display:flex;gap:6px;flex-wrap:wrap;justify-content:center;">
            ${result.tags.map(t => `<span class="topic-badge">${t}</span>`).join('')}
          </div>` : ''}
      </div>
    `;
  } catch (e) {
    content.innerHTML = `<div style="color:var(--danger);">Lỗi: ${e.message}</div>`;
  }
}

async function loadSimilarPapers(paperId) {
  const content = document.getElementById('detail-content');
  content.innerHTML = '<div class="loading"><div class="spinner"></div></div>';
  try {
    const result = await api('GET', `/api/papers/${paperId}/similar`);
    const similar = result.similar_papers;
    if (similar.length === 0) {
      content.innerHTML = '<div class="empty-state"><div class="icon">✅</div><p>Không tìm thấy paper nào tương tự!</p></div>';
      return;
    }
    content.innerHTML = `
      <div style="font-size:13px;color:var(--text2);margin-bottom:12px;">Tìm thấy ${similar.length} paper có nội dung tương tự:</div>
      ${similar.map(p => `
        <div style="padding:12px;background:var(--bg3);border-radius:8px;margin-bottom:10px;">
          <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:10px;">
            <a href="${p.url}" target="_blank" style="color:var(--accent2);font-size:13px;font-weight:600;text-decoration:none;flex:1;">${p.title}</a>
            <span style="background:var(--accent);color:#fff;padding:3px 10px;border-radius:20px;font-size:12px;white-space:nowrap;">${p.similarity}%</span>
          </div>
          <div style="font-size:12px;color:var(--text2);margin-top:4px;">${p.authors?.split(',').slice(0,2).join(', ')} · ${p.published_date}</div>
        </div>
      `).join('')}
    `;
  } catch (e) {
    content.innerHTML = `<div style="color:var(--danger);">Lỗi: ${e.message}</div>`;
  }
}
