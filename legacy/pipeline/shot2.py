import asyncio,sys
from shot import fonts
from playwright.async_api import async_playwright
async def main(w):
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':w,'height':900})
        await pg.route('**/fonts.googleapis.com/**',fonts);await pg.route('**/fonts.gstatic.com/**',fonts)
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(6000)
        for sid in ['model','ranking']:
            el=await pg.query_selector('#'+sid); await el.screenshot(path=f'/home/claude/work/s_{sid}_{w}.png')
        print('errors',errs); await b.close()
asyncio.run(main(int(sys.argv[1])))
