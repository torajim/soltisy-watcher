// 피드 구성 (순수 함수).

export const TYPE_FILTERS = [
  { id: "all", label: "전체" },
  { id: "outer", label: "아우터" },
  { id: "top", label: "상의" },
  { id: "bottom", label: "하의" },
  { id: "shoes", label: "신발" },
  { id: "etc", label: "잡화" },
];

export const GENDER_FILTERS = [
  { id: "men", label: "남성" },
  { id: "women", label: "여성" },
  { id: "all", label: "전체" },
];

/** 설정한 성별에 맞는 상품인지. 성별이 없는 예전 데이터는 남성, 남녀 공용은 양쪽 모두에 나온다. */
export function matchesGender(p, gender) {
  if (!gender || gender === "all") return true;
  const g = p.gender || "men";
  return g === gender || g === "unisex";
}

/** 브랜드별 신상품 순서를 유지하면서 브랜드를 번갈아 섞는다 (한 브랜드만 계속 나오지 않도록). */
export function interleave(products, brandOrder) {
  const groups = new Map(brandOrder.map((id) => [id, []]));
  for (const p of products) {
    if (!groups.has(p.brand)) groups.set(p.brand, []);
    groups.get(p.brand).push(p);
  }
  for (const list of groups.values()) list.sort((a, b) => (a.rank ?? 0) - (b.rank ?? 0));
  const lists = [...groups.values()];
  const out = [];
  for (let i = 0; lists.some((l) => i < l.length); i++) {
    for (const l of lists) if (i < l.length) out.push(l[i]);
  }
  return out;
}

/** 상단 탭에 보일 브랜드: 바로가기 전용 브랜드와 지금 상품이 하나도 없는 브랜드는 뺀다. */
export function tabBrands(brands, products) {
  const has = new Set(products.map((p) => p.brand));
  return brands.filter((b) => !b.link && has.has(b.id));
}

/** brands 가 비어 있으면 모든 브랜드. 여러 브랜드를 고를 수 있다. */
export function filterProducts(products, { brands = [], type = "all" } = {}) {
  const pick = new Set(brands);
  return products.filter((p) => (!pick.size || pick.has(p.brand)) && (type === "all" || p.type === type));
}

/** 고른 브랜드 목록을 정리한다: 예전 저장값(brand 하나)도 받고, 지금 고를 수 없는 브랜드는 뺀다. */
export function normalizeBrands(prefs, available) {
  let list = Array.isArray(prefs?.brands) ? prefs.brands : prefs?.brand && prefs.brand !== "all" ? [prefs.brand] : [];
  if (available) {
    const ok = new Set(available);
    list = list.filter((id) => ok.has(id));
  }
  return [...new Set(list)];
}

/** 같은 브랜드 조합이면 고른 순서와 상관없이 같은 키 (마지막으로 보던 위치 저장용). */
export function brandsKey(brands) {
  return brands.length ? [...brands].sort().join(",") : "all";
}

export function formatPrice(n) {
  return "₩" + Number(n || 0).toLocaleString("ko-KR");
}

export function discountRate(p) {
  if (!p.originalPrice || p.originalPrice <= p.price) return 0;
  return Math.round((1 - p.price / p.originalPrice) * 100);
}

export function timeAgo(iso, now = Date.now()) {
  const t = Date.parse(iso);
  if (!t) return "";
  const m = Math.max(0, Math.round((now - t) / 60000));
  if (m < 1) return "방금";
  if (m < 60) return `${m}분 전`;
  const h = Math.round(m / 60);
  if (h < 24) return `${h}시간 전`;
  return `${Math.round(h / 24)}일 전`;
}

/**
 * 이번 수집에 실패해 이전 데이터를 보여주는 브랜드면 안내 문구, 아니면 null.
 * updatedAt 은 그 브랜드를 마지막으로 성공적으로 수집한 시각이다.
 */
export function staleNotice(brand, now = Date.now()) {
  if (!brand || brand.ok || brand.link) return null;
  const ago = timeAgo(brand.updatedAt, now);
  return ago ? `${brand.name} 수집 실패 · ${ago} 데이터예요` : `${brand.name} 수집 실패 · 표시할 데이터가 없어요`;
}

/**
 * 저장해 둔 위치를 현재 목록의 인덱스로 바꾼다.
 * 상품 id 로 찾고(새 상품이 앞에 추가돼도 같은 상품으로 돌아감), 없어졌으면 비슷한 순서로 간다.
 */
export function restoreIndex(list, saved) {
  if (!saved || !list.length) return 0;
  const i = list.findIndex((p) => p.id === saved.id);
  if (i >= 0) return i;
  const n = Number(saved.index);
  return Number.isInteger(n) && n > 0 ? Math.min(n, list.length - 1) : 0;
}

/** 이미지를 붙여둘 카드 범위 (현재 카드 앞 1장 ~ 뒤 2장). 나머지 카드는 이미지를 뗀다. */
export function imageWindow(current, total, before = 1, after = 2) {
  if (total <= 0) return { from: 0, to: -1 };
  const c = Math.max(0, Math.min(total - 1, current));
  return { from: Math.max(0, c - before), to: Math.min(total - 1, c + after) };
}
