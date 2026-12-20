from playwright.sync_api import sync_playwright
import sys
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='msedge')
 p=b.new_page(viewport={'width':375,'height':800})
 p.set_default_timeout(40000)
 errors=[]
 p.on('pageerror',lambda e:errors.append(str(e)))
 p.goto(sys.argv[1],timeout=90000)
 p.wait_for_selector('#state:has-text("Connected")')
 assert p.locator('#crops img').first.evaluate('e=>e.naturalWidth')>0
 for l in ['mr','hi','en']:
    p.select_option('#lang',l)
    p.wait_for_selector('html[lang='+l+']')
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth')
    print(l,p.locator('#cards summary').count())
 p.set_input_files('#file',{'name':'bad.png','mimeType':'image/png','buffer':b'bad'})
 p.wait_for_selector('#message:has-text("clear")')
 p.click('#clear')
 p.evaluate("""async()=>{let dt=new DataTransfer();let photo=await fetch('assets/Soyabean_field.jpg');dt.items.add(new File([await photo.blob()],'soy.jpg',{type:'image/jpeg'}));document.querySelector('#drop').dispatchEvent(new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true}))}""")
 p.select_option('#crop','Soybean')
 p.click('#go')
 p.wait_for_selector('#report:has-text("Synthetic")')
 assert 'Soybean' in p.inner_text('#report')
 assert not p.is_visible('#cam')
 assert p.pdf().startswith(b'%PDF')
 p.click('#clear')
 assert not p.is_visible('#result')
 assert not errors,errors
 print('Extended QA passed')
