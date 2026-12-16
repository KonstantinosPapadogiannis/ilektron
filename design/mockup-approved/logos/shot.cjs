const { chromium } = require('/home/papadooo/.npm/_npx/e41f203b7505f1fb/node_modules/playwright');
(async()=>{const b=await chromium.launch({executablePath:'/home/papadooo/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome'});
const p=await b.newPage({viewport:{width:1000,height:520}});await p.goto('file://'+__dirname+'/'+process.argv[2]);await p.waitForTimeout(800);
await p.screenshot({path:__dirname+'/'+process.argv[3],fullPage:true});await b.close();})();
