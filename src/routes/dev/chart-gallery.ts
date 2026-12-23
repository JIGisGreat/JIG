/* The development page's charts (docs/graph/charts.md#the-gallery): one of each kind ECharts
   draws for JIG, in the theme, and two of 100,000 points to time. Made-up data, the same each
   time (a seeded random), so screenshots compare. */

export interface GalleryChart {
	id: string;
	name: string;
	option: unknown;
}

/** Numbers between 0 and 1, the same each time for a seed (mulberry32). */
function seeded(seed: number): () => number {
	let a = seed;
	return () => {
		a = (a + 0x6d2b79f5) | 0;
		let t = Math.imul(a ^ (a >>> 15), 1 | a);
		t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
		return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
	};
}

const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

/** A walk of `n` points, for a long line. */
function walk(n: number, seed: number): [number, number][] {
	const r = seeded(seed);
	let y = 50;
	return Array.from({ length: n }, (_, i) => [i, (y += r() - 0.5)]);
}

/** `n` points in two clouds, for a big scatter. */
function cloud(n: number, seed: number): [number, number][] {
	const r = seeded(seed);
	const normal = () => (r() + r() + r() + r() - 2) * 1.2;
	return Array.from({ length: n }, (_, i) => (i % 2 ? [3 + normal(), 4 + normal()] : [6 + normal(), 2 + normal()]));
}

/** Violins of three made-up spreads, as the Chart node makes them (an outline and quartiles). */
function violins(r: () => number): unknown {
	const spreads = [[50, 8], [62, 14], [45, 5]].map(([mean, sd]) =>
		Array.from({ length: 300 }, () => mean + (r() + r() + r() + r() - 2) * sd * 1.2).sort((a, b) => a - b));
	const q = (v: number[], p: number) => v[Math.round((v.length - 1) * p)];
	const outline = (v: number[]) => Array.from({ length: 40 }, (_, j) => {
		const y = v[0] + ((v[v.length - 1] - v[0]) * j) / 39;
		const h = (v[v.length - 1] - v[0]) / 10;
		return [y, v.reduce((s, x) => s + Math.exp(-0.5 * ((y - x) / h) ** 2), 0)];
	});
	const outlines = spreads.map(outline);
	const widest = Math.max(...outlines.flat().map(([, d]) => d));
	return {
		xAxis: { type: 'category', data: ['Small', 'Medium', 'Large'] }, yAxis: { type: 'value', scale: true }, tooltip: { trigger: 'item' },
		series: [{ name: 'Time', type: 'custom', renderItem: 'violin',
			itemPayload: { outlines: outlines.map((o) => o.map(([y, d]) => [y, d / widest])), slot: 0, slots: 1 },
			dimensions: ['Size', null, null, null, null, null], encode: { x: 0, y: [1, 2, 3, 4, 5], tooltip: [1, 2, 3, 4, 5] },
			data: spreads.map((v, i) => [i, v[0], q(v, 0.25), q(v, 0.5), q(v, 0.75), v[v.length - 1]])
		}]
	};
}

/** Points counted into hexagons, 20 across, as the Chart node counts them. */
function hexes(points: [number, number][]): unknown {
	const xs = points.map((p) => p[0]), ys = points.map((p) => p[1]);
	const [x0, x1, y0, y1] = [Math.min(...xs), Math.max(...xs), Math.min(...ys), Math.max(...ys)];
	const rad = 1 / (20 * Math.sqrt(3)), dx = rad * Math.sqrt(3), dy = rad * 1.5;
	const counts = new Map<string, [number, number, number]>();
	for (const [x, y] of points) {
		const v = (y - y0) / (y1 - y0), u = (x - x0) / (x1 - x0);
		const j = Math.round(v / dy), i = Math.round(u / dx - (j & 1) / 2);
		const cx = (i + (j & 1) / 2) * dx, cy = j * dy, key = `${i},${j}`;
		const c = counts.get(key) ?? [x0 + cx * (x1 - x0), y0 + cy * (y1 - y0), 0];
		c[2]++;
		counts.set(key, c);
	}
	const data = [...counts.values()];
	return {
		xAxis: { type: 'value', scale: true }, yAxis: { type: 'value', scale: true }, tooltip: { trigger: 'item' }, grid: { bottom: 56 },
		visualMap: { min: 1, max: Math.max(...data.map((d) => d[2])), dimension: 2, calculable: true, orient: 'horizontal', left: 'center', bottom: 0 },
		series: [{ name: 'Points', type: 'custom', renderItem: 'hexbin', clip: true, itemPayload: { rx: rad * (x1 - x0), ry: rad * (y1 - y0) },
			dimensions: ['x', 'y', null], encode: { x: 0, y: 1, tooltip: [2] }, data }]
	};
}

/** The gallery, made when the page opens (the long ones take a moment). */
export function gallery(): GalleryChart[] {
	const r = seeded(7);
	const n = (lo: number, hi: number) => Math.round(lo + r() * (hi - lo));
	return [
		{ id: 'bar', name: 'Bar', option: {
			legend: {}, xAxis: { type: 'category', data: months.slice(0, 6) }, yAxis: { type: 'value' },
			series: ['North', 'South', 'West'].map((name) => ({ name, type: 'bar', data: months.slice(0, 6).map(() => n(20, 90)) }))
		} },
		{ id: 'line', name: 'Line and area', option: {
			legend: {}, xAxis: { type: 'category', boundaryGap: false, data: months }, yAxis: { type: 'value' },
			series: [
				{ name: 'Visits', type: 'line', data: months.map(() => n(200, 600)) },
				{ name: 'Sign-ups', type: 'line', areaStyle: { opacity: 0.25 }, data: months.map(() => n(50, 200)) }
			]
		} },
		{ id: 'pie', name: 'Pie and donut', option: {
			legend: { orient: 'vertical', left: 0 },
			series: [{ type: 'pie', radius: ['45%', '72%'], center: ['62%', '50%'], data: ['Text', 'Images', 'Audio', 'Video', 'Other'].map((name) => ({ name, value: n(10, 60) })) }]
		} },
		{ id: 'scatter', name: 'Scatter and bubble', option: {
			xAxis: {}, yAxis: {},
			series: [{ type: 'scatter', data: Array.from({ length: 40 }, () => ({ value: [n(0, 100), n(0, 100)], symbolSize: n(4, 24) })) }]
		} },
		{ id: 'heatmap', name: 'Heatmap', option: {
			xAxis: { type: 'category', data: Array.from({ length: 12 }, (_, i) => `${i * 2}h`) }, yAxis: { type: 'category', data: days },
			visualMap: { min: 0, max: 10, calculable: true, orient: 'horizontal', left: 'center', bottom: 0 },
			grid: { bottom: 56 },
			series: [{ type: 'heatmap', data: days.flatMap((_, y) => Array.from({ length: 12 }, (_, x) => [x, y, n(0, 10)])) }]
		} },
		{ id: 'treemap', name: 'Treemap', option: {
			series: [{ type: 'treemap', breadcrumb: { show: false }, data: [
				{ name: 'Workflows', value: 40, children: [{ name: 'Daily', value: 25 }, { name: 'Images', value: 15 }] },
				{ name: 'Chats', value: 30 }, { name: 'Files', value: 20 }, { name: 'Tasks', value: 10 }
			] }]
		} },
		{ id: 'sunburst', name: 'Sunburst', option: {
			series: [{ type: 'sunburst', radius: ['15%', '90%'], data: [
				{ name: 'Engine', children: [{ name: 'Nodes', value: 8 }, { name: 'Runs', value: 5 }] },
				{ name: 'Editor', children: [{ name: 'Graph', value: 6 }, { name: 'Docs', value: 3 }, { name: 'Chat', value: 4 }] }
			] }]
		} },
		{ id: 'graph', name: 'Network graph', option: {
			series: [{ type: 'graph', layout: 'force', roam: true, label: { show: true }, force: { repulsion: 120, edgeLength: 60 },
				data: ['Agent', 'Chat', 'Tools', 'Docs', 'Files', 'Tasks'].map((name, i) => ({ name, symbolSize: i ? 18 : 30 })),
				links: [['Agent', 'Chat'], ['Agent', 'Tools'], ['Tools', 'Docs'], ['Tools', 'Files'], ['Tools', 'Tasks'], ['Chat', 'Docs']].map(([source, target]) => ({ source, target }))
			}]
		} },
		{ id: 'radar', name: 'Radar', option: {
			legend: { bottom: 0 }, radar: { indicator: ['Speed', 'Cost', 'Quality', 'Range', 'Ease'].map((name) => ({ name, max: 10 })) },
			series: [{ type: 'radar', data: [{ name: 'Small', value: [9, 9, 5, 4, 8] }, { name: 'Large', value: [4, 3, 9, 9, 6] }] }]
		} },
		{ id: 'parallel', name: 'Parallel', option: {
			parallelAxis: ['Size', 'Speed', 'Score', 'Cost'].map((name, dim) => ({ dim, name })),
			series: [{ type: 'parallel', lineStyle: { width: 1, opacity: 0.6 }, data: Array.from({ length: 20 }, () => [n(1, 9), n(10, 90), n(0, 100), n(1, 50)]) }]
		} },
		{ id: 'gauge', name: 'Gauge', option: {
			series: [{ type: 'gauge', progress: { show: true }, title: { offsetCenter: [0, '75%'] }, detail: { formatter: '{value}%', offsetCenter: [0, '45%'] }, data: [{ value: 72, name: 'Done' }] }]
		} },
		{ id: 'pictogram', name: 'Pictogram', option: {
			xAxis: { type: 'category', data: ['Mon', 'Tue', 'Wed'] }, yAxis: { type: 'value' },
			series: [{ type: 'pictorialBar', symbol: 'roundRect', symbolRepeat: true, symbolSize: [14, 6], symbolMargin: 2, data: [12, 20, 16] }]
		} },
		{ id: 'stream', name: 'Streamgraph', option: {
			singleAxis: { type: 'value', top: 40, bottom: 30 }, legend: { top: 0 },
			series: [{ type: 'themeRiver', data: ['Text', 'Images', 'Audio'].flatMap((name) => Array.from({ length: 12 }, (_, i) => [i, n(5, 40), name])) }]
		} },
		{ id: 'bullet', name: 'Bullet', option: {
			xAxis: { type: 'value' }, yAxis: { type: 'category', data: ['Revenue', 'Profit', 'Orders'], inverse: true }, legend: { type: 'scroll', top: 0 },
			series: [
				{ name: 'Actual', type: 'bar', barWidth: '36%', barGap: '-100%', data: [72, 48, 85] },
				{ name: 'Target', type: 'scatter', symbol: 'rect', symbolSize: [3, 22], z: 3, data: [[80, 0], [40, 1], [90, 2]] },
				...[60, 80, 100].map((top, i) => ({ name: `Band ${i + 1}`, type: 'bar', barWidth: '72%', barGap: '-100%', z: 1, itemStyle: { color: 'rgba(128,128,128,0.16)', borderRadius: 0 }, data: [top, top, top] }))
			]
		} },
		{ id: 'waterfall', name: 'Waterfall', option: {
			xAxis: { type: 'category', data: ['Start', 'Sales', 'Refunds', 'Costs', 'Grant'] }, yAxis: { type: 'value' }, tooltip: { trigger: 'item' },
			series: [
				[[0, 0, 40, 40], [1, 40, 75, 35], [4, 37, 52, 15]],
				[[2, 75, 67, -8], [3, 67, 37, -30]]
			].map((data, i) => ({ name: i ? 'Change −' : 'Change +', type: 'custom', renderItem: 'span', itemPayload: { across: false }, dimensions: ['x', 'from', 'to', 'Change'], encode: { x: 0, y: [1, 2], tooltip: [3], itemName: 0 }, data }))
		} },
		{ id: 'gantt', name: 'Gantt', option: {
			xAxis: { type: 'time', scale: true }, yAxis: { type: 'category', data: ['Plan', 'Build', 'Test', 'Ship'], inverse: true }, tooltip: { trigger: 'item' },
			series: [{ name: 'Task', type: 'custom', renderItem: 'span', itemPayload: { across: true },
				dimensions: [{ name: 'Task', type: 'int' }, { name: 'Start', type: 'time' }, { name: 'End', type: 'time' }],
				encode: { x: [1, 2], y: 0, tooltip: [1, 2] },
				data: [['Plan', '2026-01-05', '2026-01-16'], ['Build', '2026-01-12', '2026-02-13'], ['Test', '2026-02-02', '2026-02-20'], ['Ship', '2026-02-20', '2026-02-27']]
					.map(([name, a, b], i) => ({ name, value: [i, a, b] }))
			}]
		} },
		{ id: 'violin', name: 'Violin', option: violins(r) },
		{ id: 'hexbin', name: 'Hexbin', option: hexes(cloud(4000, 9)) },
		{ id: 'wordcloud', name: 'Word cloud', option: {
			series: [{ type: 'wordCloud', shape: 'circle', width: '96%', height: '92%', sizeRange: [11, 48], rotationRange: [0, 0], gridSize: 6, shrinkToFit: true,
				data: ['nodes', 'workflow', 'agent', 'chat', 'tools', 'charts', 'files', 'tasks', 'docs', 'models', 'images', 'prompts', 'skills', 'groups', 'links', 'runs', 'widgets', 'layouts']
					.map((name, i) => ({ name, value: 100 / (i + 1) + n(0, 4) }))
			}]
		} },
		{ id: 'map', name: 'Map of the world', option: {
			visualMap: { min: 0, max: 100, calculable: true, orient: 'horizontal', right: 0, bottom: 0 },
			series: [{ type: 'map', map: 'world', top: 8, bottom: 64, name: 'Share',
				data: ['Canada', 'United States of America', 'Brazil', 'France', 'Germany', 'India', 'China', 'Japan', 'Australia', 'South Africa', 'Russia', 'Mexico']
					.map((name) => ({ name, value: Math.round(r() * 100) })) }]
		} },
		{ id: 'provinces', name: 'Map of a country', option: {
			visualMap: { min: 0, max: 15, calculable: true, orient: 'horizontal', right: 0, bottom: 0 },
			series: [{ type: 'map', map: 'CA', top: 8, bottom: 64, name: 'People (millions)', unplaced: ['Vinland'],
				data: [['Ontario', 15.6], ['Québec', 8.9], ['British Columbia', 5.6], ['Alberta', 4.8], ['Manitoba', 1.5], ['Saskatchewan', 1.2],
					['Nova Scotia', 1.1], ['New Brunswick', 0.8], ['Newfoundland and Labrador', 0.5], ['Prince Edward Island', 0.2]]
					.map(([name, value]) => ({ name, value })) }]
		} },
		{ id: 'held', name: 'A picture from the web, held', option: {
			xAxis: { type: 'category', data: ['A', 'B'] }, yAxis: {},
			series: [{ type: 'pictorialBar', symbol: 'image://https://pictures.example/star.png', data: [3, 5] }]
		} },
		{ id: 'long-line', name: 'Line of 100,000 points', option: {
			xAxis: { type: 'value' }, yAxis: { type: 'value', scale: true }, dataZoom: [{ type: 'inside' }, { type: 'slider' }],
			grid: { bottom: 60 }, series: [{ type: 'line', showSymbol: false, data: walk(100_000, 3) }]
		} },
		{ id: 'big-scatter', name: 'Scatter of 100,000 points', option: {
			xAxis: {}, yAxis: {}, series: [{ type: 'scatter', symbolSize: 2, itemStyle: { opacity: 0.4 }, data: cloud(100_000, 5) }]
		} }
	];
}
