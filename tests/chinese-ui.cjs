// Keep the historical Chinese acceptance scenarios explicit on fresh profiles.
module.exports = async function chinesePage(owner, options) {
  const page = await owner.newPage(options)
  await page.addInitScript(() => {
    if (location.protocol === 'http:' || location.protocol === 'https:')
      localStorage.setItem('shippilot.locale', 'zh-CN')
  })
  return page
}
