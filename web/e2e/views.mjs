/** Move between the page's views as a user does. */
export const showView = async (page, id) => {
  await page.click(`#view-${id}`);
  await page.waitFor((view) => document.body.dataset.view === view, id);
};

/** Finished results take the page to another view. Wait for that, and come back to the list of series. */
export const backToOpen = async (page) => {
  await page.waitFor(() => document.body.dataset.view !== 'open', undefined, 180_000);
  await showView(page, 'open');
};
