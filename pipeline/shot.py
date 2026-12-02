import asyncio,sys
from playwright.async_api import async_playwright
CSS="@font-face{font-family:'DM Sans';src:url(https://fonts.gstatic.com/dm.woff2) format('woff2');font-weight:100 1000;unicode-range:U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+2000-206F,U+20AC,U+2122,U+2190-2199,U+2212,U+21BB,U+27F2}@font-face{font-family:'DM Sans';src:url(https://fonts.gstatic.com/dmx.woff2) format('woff2');font-weight:100 1000;unicode-range:U+0100-024F,U+1E00-1EFF}"
async def fonts(route):
    u=route.request.url
    if 'googleapis' in u: await route.fulfill(body=CSS,content_type='text/css')
    elif 'dmx' in u: await route.fulfill(path='/home/claude/work/dmx.woff2',content_type='font/woff2')
    else: await route.fulfill(path='/home/claude/work/dm.woff2',content_type='font/woff2')
async def main(w=1280):
    async with async_playwright() as p:
        b=await p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox'])
        pg=await b.new_page(viewport={'width':w,'height':900})
        await pg.route('**/fonts.googleapis.com/**',fonts);await pg.route('**/fonts.gstatic.com/**',fonts)
        errs=[];pg.on('pageerror',lambda e:errs.append(str(e)))
        await pg.goto('http://localhost:8765/index.html');await pg.wait_for_timeout(7000)
        await pg.screenshot(path=f'/home/claude/work/p_full_{w}.png',full_page=True)
        await pg.mouse.move(min(w-400,600),640);await pg.wait_for_timeout(400);await pg.screenshot(path=f'/home/claude/work/p_top_{w}.png')
        print('errors',errs)
        await b.close()
if __name__=="__main__": asyncio.run(main(int(sys.argv[1]) if len(sys.argv)>1 else 1280))
