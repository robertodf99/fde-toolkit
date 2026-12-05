// Public SDK entry module. In-repository facets are architectural call targets.
export function manageItems(input: unknown) { return itemsFacet.apply(input); }
export function transferItems(input: unknown) { return transfersFacet.transferItems(input); }
export function observeEvents() { return networkProvider.readEvents(); }
