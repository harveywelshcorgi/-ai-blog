const form = document.getElementById('generatorForm');
const resultsContainer = document.getElementById('resultsContainer');
const emptyState = document.getElementById('emptyState');

function collectPayload() {
  const keywords = document.getElementById('keywords').value
    .split(/\n|,/)
    .map(v => v.trim())
    .filter(Boolean);

  return {
    keywords,
    tone: document.getElementById('tone').value,
    audience: document.getElementById('audience').value,
    content_goal: document.getElementById('contentGoal').value,
    length: document.getElementById('length').value,
    include_seo: document.getElementById('includeSeo').checked,
    include_image_prompt: document.getElementById('includeImagePrompt').checked,
    batch_count: parseInt(document.getElementById('batchCount').value || '1', 10),
    schedule_date: document.getElementById('scheduleDate').value || ''
  };
}

function toast(message) {
  let node = document.querySelector('.toast');
  if (!node) {
    node = document.createElement('div');
    node.className = 'toast';
    document.body.appendChild(node);
  }
  node.textContent = message;
  node.classList.add('show');
  setTimeout(() => node.classList.remove('show'), 2300);
}

function updateDashboard(dashboard) {
  document.getElementById('metricTotal').textContent = dashboard.total_jobs;
  document.getElementById('metricScheduled').textContent = dashboard.scheduled_jobs;
  document.getElementById('metricAvg').textContent = dashboard.avg_sections;
  document.getElementById('metricTone').textContent = dashboard.tones_used.join(', ');
  document.getElementById('heroTotal').textContent = dashboard.total_jobs;
  document.getElementById('heroScheduled').textContent = dashboard.scheduled_jobs;
  document.getElementById('heroAvg').textContent = dashboard.avg_sections;
}

function renderResults(articles) {
  emptyState.style.display = articles.length ? 'none' : 'block';
  resultsContainer.innerHTML = articles.map(article => {
    const sectionItems = article.sections.map(section => `
      <div class="result-block">
        <h5>${section.heading}</h5>
        <p>${section.body}</p>
      </div>
    `).join('');

    return `
      <article class="result-card">
        <div class="result-top">
          <div>
            <h4>${article.title}</h4>
            <div class="result-meta">키워드: <code class="inline">${article.keyword}</code> · 슬러그: <code class="inline">${article.slug}</code> · 생성시각: ${article.created_at}</div>
          </div>
          <div class="status-pill">${article.status}</div>
        </div>
        <div class="result-body">
          <div class="result-grid">
            <div class="result-block">
              <h5>도입문</h5>
              <p>${article.intro}</p>
            </div>
            <div class="result-block">
              <h5>메타 설명</h5>
              <p>${article.meta_description || '비활성화됨'}</p>
            </div>
          </div>
          <div class="result-block">
            <h5>SEO 소제목</h5>
            <ul>${article.outline.map(item => `<li>${item}</li>`).join('')}</ul>
          </div>
          ${sectionItems}
          <div class="result-grid">
            <div class="result-block">
              <h5>결론</h5>
              <p>${article.conclusion}</p>
            </div>
            <div class="result-block">
              <h5>이미지 프롬프트</h5>
              <p>${article.image_prompt || '비활성화됨'}</p>
              <p><strong>예약 발행:</strong> ${article.scheduled_at}</p>
            </div>
          </div>
        </div>
      </article>
    `;
  }).join('');
}

form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const payload = collectPayload();
  if (!payload.keywords.length) {
    toast('키워드를 1개 이상 입력해주세요.');
    return;
  }

  const submitButton = form.querySelector('button[type="submit"]');
  submitButton.disabled = true;
  submitButton.textContent = '생성 중...';

  try {
    const res = await fetch('/api/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || '생성 실패');
    updateDashboard(data.dashboard);
    renderResults(data.articles);
    toast(`총 ${data.articles.length}건 생성 완료`);
  } catch (err) {
    toast(err.message || '오류가 발생했습니다.');
  } finally {
    submitButton.disabled = false;
    submitButton.textContent = '글 생성 실행';
  }
});

async function submitExport(endpoint, filename) {
  const payload = collectPayload();
  if (!payload.keywords.length) {
    toast('먼저 키워드를 입력해주세요.');
    return;
  }
  try {
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    if (!res.ok) throw new Error('내보내기 실패');
    const blob = await res.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    a.click();
    window.URL.revokeObjectURL(url);
    toast(`${filename} 다운로드 시작`);
  } catch (err) {
    toast(err.message || '내보내기 중 오류');
  }
}

document.getElementById('markdownExport').addEventListener('click', () => {
  submitExport('/api/export/markdown', 'ai-blog-post.md');
});

document.getElementById('csvExport').addEventListener('click', () => {
  submitExport('/api/export/csv', 'ai-blog-posts.csv');
});
