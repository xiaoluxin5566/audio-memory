import { expect, test } from '@playwright/test';

test('uploading a transcript makes a profile and insight accessible from the normal app', async ({ page }) => {
  let uploaded = false;
  await page.route(/^https?:\/\/[^/]+\/api\//, async route => {
    const path = new URL(route.request().url()).pathname;
    if (path === '/api/health') return route.fulfill({ json: { status: 'ok', profile: 'production', daily_insights: 'enabled' } });
    if (path === '/api/jobs/active' || path.endsWith('/reanalysis-batches/active')) return route.fulfill({ json: null });
    if (path === '/api/session') return route.fulfill({ json: { token: 'test-session' } });
    if (path === '/api/feed' || path === '/api/history') return route.fulfill({ json: { days: [], todos: [] } });
    if (path === '/api/providers') return route.fulfill({ json: { providers: [] } });
    if (path.startsWith('/api/daily-insights/transcripts/')) {
      expect(route.request().method()).toBe('PUT');
      expect(route.request().postDataJSON()).toEqual({ date: '2026-11-21', content: '我：准备评审。' });
      uploaded = true;
      return route.fulfill({ status: 202, json: { accepted: true, date: '2026-11-21' } });
    }
    if (path === '/api/daily-insights') return route.fulfill({ json: uploaded ? [{
      date: '2026-11-21', revision: 'day-1', status: 'ready', prompt_version: 'V1.4', cards: [{
        event_id: 'E1', scene: '工作沟通', title: '评审准备', recap: '准备材料', insight: '列出比较维度',
        solution: '形成一页对照表', sources: [],
      }],
    }] : [] });
    if (path === '/api/daily-insights/profile') return route.fulfill({ json: {
      days: [{ date: '2026-11-21', markdown: '# 近期关注\n- 我在准备评审。', changes: [] }],
      pending: [], error: null,
    } });
    return route.fulfill({ status: 404, json: { detail: 'not found' } });
  });
  await page.goto('/');
  await page.getByLabel('逐字稿文件').setInputFiles({ name: '2026-11-21.txt', mimeType: 'text/plain', buffer: Buffer.from('我：准备评审。') });
  await page.getByRole('button', { name: '生成画像与洞察' }).click();
  await expect(page.getByRole('heading', { name: '评审准备' })).toBeVisible();
  await page.getByRole('button', { name: /查看洞察/ }).click();
  await expect(page.getByText('形成一页对照表')).toBeVisible();
  await page.getByRole('button', { name: '用户画像' }).click();
  await expect(page.getByText('我在准备评审。')).toBeVisible();
});
