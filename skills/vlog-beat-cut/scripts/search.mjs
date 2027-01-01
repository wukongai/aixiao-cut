// Codex host adapter. Pass the public search tool, never a shell or a user URL.
export async function searchStock(plan, webRun) {
  if (!plan || plan.schema !== 1 || !/^[a-f0-9]{64}$/.test(plan.key) ||
      plan.status !== 'needs_search' || plan.local_only !== false ||
      !(plan.required > 0 && plan.required <= 12) ||
      !Array.isArray(plan.queries) || !plan.queries.length || plan.queries.length > 12 ||
      !plan.queries.every(q => /^site:pexels\.com\/video\/ [a-zA-Z0-9\u3400-\u9fff -]{2,108}$/.test(q)
       && !/\d{5}|token|password|api key|http|手机号码|家庭住址/i.test(q))) {
    throw new Error('没有搜索缺口或关键词不合规，请用本次备料请求。');
  }
  if (typeof webRun !== 'function') throw new Error('需要宿主联网搜索能力。');
  const results = [];
  for (const q of plan.queries) {
    const r = await webRun({search_query:[{q}],response_length:'long'});
    const body = typeof r === 'string' ? r : JSON.stringify(r);
    const matches = body.match(/https:\/\/www\.pexels\.com\/(?:[a-z-]+\/)?video\/[a-z0-9-]*\d+\//ig) || [];
    results.push([...new Set(matches)].slice(0,100));
  }
  return {key:plan.key, results};
}
