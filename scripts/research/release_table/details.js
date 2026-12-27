function sourceLink(url, label) {
  if (!/^https?:\/\//i.test(url)) return esc(label);
  const a = document.createElement('a');
  a.href = url;
  a.textContent = label;
  a.target = '_blank';
  a.rel = 'noopener noreferrer';
  return a.outerHTML;
}

function showPanel(title, body) {
  $('article').innerHTML = '<h2 id="panel-title">' + esc(title) + '</h2>' + body;
  const modal = $('dialog');
  modal.setAttribute('aria-labelledby', 'panel-title');
  modal.showModal();
  modal.scrollTop = 0;
}

function stockDetail(i, symbol) {
  const e = events[i];
  const [, name, market, disclosed] = stocks.find(s => s[0] === symbol);
  const value = prices[symbol][i][period];
  const span = windows[market][i][period];
  const bench = {CN:'沪深 300', HK:'盈富基金', US:'QQQ'}[market];
  const interval = document.querySelector('[data-p="' + period + '"]').textContent;
  let info = '<h3>' + esc(name) + ' · ' + esc(interval) + '　' + esc(pct(value)) + '</h3>';
  if (span) {
    const [start, end, ref] = span;
    const delta = value == null ? '无观测' : pct(value - ref).replace('%', ' 个百分点');
    info += '<p>' + esc(start) + ' 收盘 → ' + esc(end) + ' 收盘<br>' +
      bench + ' ' + esc(pct(ref)) + '　相对基准 ' + esc(delta) + '</p>';
    if (value == null) info += '<p>窗口内缺少有效行情，或跨已知拆股日。</p>';
  } else {
    info += '<p>行情未覆盖完整的交易窗口。</p>';
  }
  const relation = e.links[symbol];
  info += stockPath(i, symbol, market);
  if (parts[symbol]) {
    const role=relation ? "昇腾关联" : mark(e,symbol) ? "间接观察" : "同期对照";
    return info + '<p>'+role+' · 未确认该事件的直接供货。</p>' +
      partner(stocks.find(r=>r[0]===symbol), e.date);
  }
  if (!relation) return info + '<p>同期对照 · 此事件未标记该股的业务关联。</p>';
  const role = market === 'CN' ? '昇腾整机生态 · ' + esc(disclosed) + ' 披露' :
    relation[0]==="模型发行方" ? '发行方关联' : '厂商合作关联';
  return info + '<p><strong>' + role + '</strong><br>' + esc(relation[0]) +
    '　' + sourceLink(relation[1], '关系来源') + '</p>';
}

function showDetail(i, symbol) {
  const e = events[i];
  const time = e.utc ? e.utc.replace('T', ' ').replace('Z', ' UTC') : e.evening_cn?'北京时间晚间':'仅有日期';
  let body = '<p>' + esc([e.date, e.kind, e.modality, time].join(' · ')) + '</p>';
  if (symbol) body += stockDetail(i, symbol);
  body += feedbackDetail(e);
  if (e.signal) body += signalDetail(e.signal);
  const o=e.openness;
  body += '<h3>事件日 · '+esc(o.status)+'</h3><p>'+esc(o.note)+'　'+sourceLink(o.source,'分类依据')+'</p>';
  if (o.note!==e.evidence) body += '<h3>事件依据</h3><p>' + esc(e.evidence) + '　' + sourceLink(e.source, '查看原文') + '</p>';
  if (e.ascend && e.ascend[0] !== e.evidence) {
    body += '<p>' + esc(e.ascend[0]) + '　' + sourceLink(e.ascend[1], '昇腾适配依据') + '</p>';
  }
  if (e.weights) body += '<p>' + sourceLink(e.weights, '公开权重记录') +
    '　该记录不证明发布当日已开放权重。</p>';
  showPanel(e.maker + ' · ' + e.title, body);
}

$('#about').onclick = () => {
  const partners = stocks.filter(s => s[2] === 'CN' && !parts[s[0]]).map(([code, name, , date, note, link]) =>
    '<p>' + sourceLink(link, name + ' ' + code) + ' · ' + esc(date) + '<br>' + esc(note) + '</p>');
  showPanel('口径与来源',
    '<h3>交易日与收盘价</h3>' +
    '<p>公告有 UTC 时刻时，分别换算到上海、香港、纽约当地时间。只有日期时，各市场直接沿用公告日期，假定收盘前已发布。</p>' +
    '<p><b>次日、后 3 日、后一周、两周、一个月</b>：从当地公告日期之后的第一个交易日起，分别累计 1、3、5、10、20 个交易日。' +
    '<br><b>首日、首日起 5 日</b>：从公告当天或下一交易日起算 1、5 日。休市或已到收盘时间（沪 15:00，港、美 16:00）则顺延，首日可能与次日相同。</p>' +
    '<p>涨跌幅 = 期末收盘价 ÷ 窗口开始前一交易日收盘价 − 1。红涨绿跌，颜色在 ±5% 封顶。' +
    '未上市、停牌、行情不全、跨已知拆股日或超出截止日均可能无观测，不按零计算。</p>' +
    '<h3>数据与统计</h3>' +
    '<p>按月：按公告日期归入自然月，每格取该月筛选后事件在所选窗口的涨跌幅中位数，不是股票自然月涨幅。折线从各事件基准收盘归零，逐日取同组有效样本的累计涨跌幅中位数。n 为有效事件数。左侧短条按本次筛选后最密集月份等比例缩放。</p>' +
    '<p>按事件：代表性模型发布、权重开放、服务更新与昇腾披露，逐条附来源。模态按本次发布的主要用途归类；通用包括综合、推理、编程等模型，也可能支持多模态。图像和视频指生成或编辑，视觉理解含文档识别，音频含语音、音乐。</p>' +
    '<p>开源许可：已公开权重且有宽松许可证据。开放权重：权重可获取，含专用许可、附加条款等情形。两类合计为已公开权重。尚未开放指权重晚于服务发布，闭源服务指专有服务。服务更新仅指在线版本升级，不视为独立权重发布。</p>' +
    '<p>市场按股票上市地，环节按本研究覆盖的业务划分。模型指表中模型发行方，云服务、芯片、整机和零部件各自独立。公司可有多个环节，同一股票只计一次。</p>' +
    '<p>事件行折线按各股局部高低点缩放，虚线为公告日或此前最近收盘，圆点对应所选窗口终点。未满所选交易日数时仅画已知部分，不计算累计涨幅。上游企业按公开证据分层，未明确关联昇腾者只作同期对照。</p>' +
    '<p>A 股用本地前复权日线，港美股用腾讯未复权日线。各市场交易日历和对照基准分别取沪深 300、盈富基金、QQQ。' +
    '格子显示个股实际涨跌幅；详情中的差额为个股减同期基准，以百分点计。</p>' +
    '<p>各列中位数按筛选后可见、有观测的事件等权计算。相同模型的不同事件分别计数，交易窗口可能重叠，不能据此推断因果。</p>' +
    '<h3>◆ 关联与昇腾整机生态</h3>' +
    '<p>◇ 间接观察：昇腾事件发生前或当天，已有华为业务或认证记录，或已有与南亚新材的材料上下游披露及南亚新材的认证记录。仅关联筛选同时包括 ◆ 和 ◇。</p>' +
    '<p>港美股按发行方、厂商合作关系及其生效日期匹配，未标记的股票仅作同期对照。' +
    'A 股须同时有模型适配披露和当时已公开的整机合作证据。合作不代表获得相关模型订单或股价必然上涨。</p>' +
    partners.join(''));
};
