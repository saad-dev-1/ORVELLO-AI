# Orvello AI ko samajhne aur badalne ki guide

**Noor Lifestyle** woh dukaan hai jo customer ko nazar aati hai. **Orvello** woh system hai jahan dukandaar us dukaan ke cash-on-delivery (COD) orders confirm karta hai. Customer website par order deta hai, Laravel uska bill aur record banata hai, aur confirmation WhatsApp, dashboard ya browser mein AI conversation se aa sakti hai. Parcel ki delivery par customer rider ko paise deta hai.

Pehli baar code khol rahe hain to [ek T-shirt ka order](#ek-t-shirt-ka-order-code-mein-kaise-chalta-hai) se shuru karein. Baad mein [tabdeeli ke liye file dhoondein](#kis-change-ke-liye-kaunsi-file-kholein), [Windows par project chalayen](#windows-par-project-chalana) ya [tests aur maslon ki list](#tests-aur-masla-dhoondne-ka-tareeqa) kholein.

## Teen folders ka naqsha

| Folder | Iska kaam | Local port |
|---|---|---|
| [orvello](orvello/) | Customer ka store aur dukandaar ka dashboard. Isi mein pages, cart, forms, charts aur mic ka button hain. | `3000` |
| [backend](backend/) | Catalog ki qeemat, final bill, order status, WhatsApp, customers aur reports. Yehi service database parhti aur likhti hai. | `8000` |
| [voice](voice/) | Awaaz sunti hai, jawab samajhti hai, agent ka agla jumla tay karti hai aur call ka result Laravel ko deti hai. | `8001` |

```text
Customer ka browser  →  Next.js store  →  Laravel API  →  MySQL
Dukandaar ka browser →  Next.js dashboard  →  Laravel API  →  MySQL
Browser ka mic       ↔  Python voice service  ↔  Laravel API
WhatsApp chat        ↔  GREEN-API  ↔  Laravel ka WhatsApp worker
```

**API** yahan do programs ke darmiyan data maangne ya bhejne ka tareeqa hai. Website ek order HTTP request mein bhejti hai aur Laravel use JSON mein jawab deta hai. **WebSocket** call ke dauran khula rehta hai, taa ke mic ki awaaz aur agent ka jawab dono usi waqt aa ja sakein. **Worker** ek alag process hai jo queue mein apni baari ka intezar karne wale messages uthata hai.

## Ek T-shirt ka order code mein kaise chalta hai

1. **Customer dukaan kholta hai.** Next.js Laravel se categories aur products mangwata hai. Demo catalog mein `essential-tee`, yaani Essential Cotton Crew Tee, ki qeemat Rs 1,299 hai. `essential-tee` us product ka *slug* hai, yaani URL aur public API mein istemal hone wala naam. Isi slug se seeder database mein product ko pehchanta hai. [CatalogSeeder.php](backend/database/seeders/CatalogSeeder.php) · [Store homepage](<orvello/src/app/(store)/page.tsx>) · [api.ts](orvello/src/lib/api.ts)
2. **Customer Add to bag dabata hai.** Cart product aur quantity ko isi browser ki `localStorage` mein rakhta hai. Page refresh karne par bag wapas milta hai. Abhi database mein koi order bana hi nahin. Cart shipping ka andaza bhi dikhata hai. [cart.ts](orvello/src/components/store/cart.ts) · [store.ts](orvello/src/lib/store.ts)
3. **Customer Place order dabata hai.** Checkout naam, mobile, shehar, pata, optional note aur har product ka slug aur quantity Next.js ke `POST /api/orders` ko deta hai. Next.js ye fields Laravel ke `POST /api/storefront/orders` ko bhejta hai. Agar mobile ya pata ghalat ho, Laravel ka `422` response form mein usi field ke paas dikhaya jata hai. [Checkout form](<orvello/src/app/(store)/checkout/page.tsx>) · [Next.js order route](orvello/src/app/api/orders/route.ts) · [Laravel validation](backend/app/Http/Requests/Storefront/StoreOrderRequest.php)
4. **Laravel bill banata hai.** Ek tee ke Rs 1,299 + Rs 250 delivery = **Rs 1,549**. Teen tees ke Rs 3,897 bante hain aur delivery free hai. Rs 3,000 par bhi shipping free hai. Laravel har product ki current qeemat database se leta hai, duplicate lines jorta hai, aur order, items aur pehle activity events ek database transaction mein likhta hai. Is tarah bill ki qeemat aur item list saath save hoti hain. [OrderService.php](backend/app/Services/OrderService.php) · [Billing rules](backend/config/orvello.php)
5. **Receipt khulti hai.** Laravel order number aur ek private receipt token wapas deta hai. Next.js cart khaali karta hai aur `/order/<order-number>?t=<token>` kholta hai. Customer ko city, masked phone aur totals nazar aate hain. Dukandaar ke dashboard par poora pata aur activity hoti hai. Receipt par packing aur delivery ke agle steps misaali text hain. [Storefront order controller](backend/app/Http/Controllers/Api/Storefront/OrderController.php) · [Receipt fields](backend/app/Http/Resources/StorefrontOrderResource.php) · [Receipt screen](orvello/src/components/store/order-success.tsx)
6. **Order confirmation ka intezar karta hai.** Aam naya order `pending` hota hai. WhatsApp configured ho aur order hold par na ho to teen messages queue hote hain. Customer ka saaf jawab, dukandaar ka manual action ya AI call ka faisla isi order ko update kar sakta hai. [WhatsAppService.php](backend/app/Services/WhatsApp/WhatsAppService.php) · [Dashboard actions](orvello/src/app/dashboard/actions.ts) · [Voice se Laravel tak](voice/app/orvello.py)

## Kaunsi language aur technology kahan lagi hai

| Technology | Project mein isse kya banaya gaya |
|---|---|
| TypeScript, TSX, React 19.3 aur Next.js 16.4.5 | `.ts` mein logic aur data types hain. `.tsx` mein React components aur HTML jaisa JSX hai. Next.js URLs ko pages se milata hai aur server par Laravel se data lata hai. Node.js is app ko chalata hai. |
| CSS, Tailwind CSS 4, Motion, Lucide aur Recharts | CSS/Tailwind rang, spacing aur mobile layout banate hain. Motion animations, Lucide icons aur Recharts dashboard ke graphs banata hai. |
| JavaScript aur Web Audio API | Browser ka `pcm-capture.js` microphone ki awaaz ko chhote packets mein badalta hai. |
| PHP aur Laravel 12 | PHP mein likhe controllers requests lete hain. Services business rules chalati hain. Eloquent models database ki tables ko PHP objects ki tarah parhne aur likhne dete hain. |
| SQL, MySQL aur SQLite | Is copy ki backend configuration MySQL select karti hai. Database ka structure PHP migrations mein hai. Backend ke tests alag, memory mein bane SQLite database par chalte hain. |
| Python, FastAPI aur Uvicorn | FastAPI voice ka WebSocket aur health endpoint deta hai. Uvicorn server chalata hai. Pydantic settings load karta hai, HTTPX Laravel aur providers se baat karta hai, NumPy audio samples sambhalta hai. |
| faster-whisper, LangGraph, LangChain/Groq aur ElevenLabs | Pehla awaaz ko text banata hai. LangGraph conversation ke steps chalata hai. Groq model customer ka matlab samajhne mein madad karta hai. ElevenLabs agent ka jawab awaaz mein bolta hai. |
| Composer, npm aur pip | Teenon hisson ki libraries install karte hain. PHP aur JavaScript ki locked versions `composer.lock` aur `package-lock.json` mein hain. Python ki `requirements.txt` zyada tar minimum versions deti hai. |

[Web packages](orvello/package.json) · [PHP packages](backend/composer.json) · [Python packages](voice/requirements.txt) · [Audio capture](orvello/public/worklets/pcm-capture.js)

## Website aur dashboard mein rasta kaise dhoondein

`orvello/src/app` mein `page.tsx` ek screen hai, `layout.tsx` shared frame hai aur `route.ts` HTTP request handle karta hai. `(store)` pages ka group hai. `[id]` URL ki badalne wali value hai. Misal ke taur par product wale `[id]` mein slug aata hai aur merchant ke order wale `[id]` mein database ka numeric ID. [Pages](orvello/src/app/) · [Reusable components](orvello/src/components/)

| Screen | Dukaan ya dashboard mein kya hota hai |
|---|---|
| `/`, `/products/<slug>` | Products dekhein, naam/category se dhoondein, sort karein, detail kholein aur cart mein daalein. |
| `/checkout`, `/order/<number>` | COD form aur apni receipt. Receipt link ke saath us order ka token chahiye. |
| `/login`, `/dashboard` | Ek configured merchant/demo account. Dashboard overview mein order counts, trends aur recent activity dikhte hain. |
| `/dashboard/orders`, `/dashboard/orders/<id>` | Search/filter, due calls, held orders, order items, status buttons, history, WhatsApp chat, transcript aur maujood recording. |
| `/dashboard/customers`, `/dashboard/customers/<phone>` | Phone se customer ki order history, repeat/flagged filters aur block/unblock. |
| `/dashboard/analytics`, `/dashboard/try-call` | Pehli screen 7/30/90 din ki reports deti hai. Doosri call ke liye relevant order ka panel kholti hai. |

Login ke baad Next.js 12 ghante ki signed cookie banata hai. Laravel ke protected dashboard API ke liye Next.js **server** alag token bhejta hai. Browser ko call ke liye sirf ek order ka das minute ka signed token milta hai. Catalog kuch waqt cache hota hai. Dashboard taaza data ke liye waqtan fawaqtan dobara request karta hai. [Session](orvello/src/lib/session.ts) · [Dashboard access](orvello/src/proxy.ts) · [Call token](orvello/src/lib/call-token.ts) · [API client](orvello/src/lib/api.ts) · [Dashboard refresh](orvello/src/components/dashboard/auto-refresh.tsx)

## Laravel aur database mein kya rakha hai

Laravel code parhne ki tarteeb **Route → Request/Controller → Service → Model → Resource** hai. Route URL pehchanta hai. Request input ki jaanch karti hai. Controller sahi service ko kaam deta hai. Model table parhta/likhta hai. Resource jawab mein bheje jane wale fields chunta hai. Frontend mein `types.ts` isi jawab ki shape bayan karta hai. [API routes](backend/routes/api.php) · [Controllers](backend/app/Http/Controllers/Api/) · [Resources](backend/app/Http/Resources/) · [Frontend types](orvello/src/lib/types.ts)

| Table | Kya rakhti hai aur doosre record se kya rishta hai |
|---|---|
| `categories`, `products` | Ek category ke kai products. Product ka slug, qeemat, photo path, active flag aur catalog details. |
| `orders` | Har order ka customer, phone, address, COD total, status, receipt token aur agle call ka waqt. |
| `order_items` | Ek order ke kai items. Order ke waqt ka naam, qeemat aur quantity copy hote hain, is liye baad ki catalog price purana bill nahin badalti. |
| `order_events` | Order kab bana, kis ne status badla, call kab hui ya hold kab laga. Dashboard ki timeline yahan se banti hai. |
| `calls` | Har attempt ki duration, outcome, language, transcript aur recording ka file path. WAV private storage mein rakhi jaati hai. |
| `whatsapp_messages` | Order se jure incoming/outgoing messages, queued/sent/failed status aur dobara bhejne ki information. |
| `blocked_customers` | Dukandaar ne kis phone ko kis wajah se block kiya. Aam customer profile us phone ke orders mila kar banti hai. |

**Migration** table ya column banane/badalne ki versioned file hai. **Seeder** shuruati ya demo data bharne ka code hai. Catalog seeder mein 5 categories aur 15 products hain. Demo seeder ek mahine ki misaali activity banata hai, jis mein 36 orders aur likhe hue call transcripts shamil hain. Seeded transcripts ke liye audio file nahin hoti. [Migrations](backend/database/migrations/) · [Catalog seeder](backend/database/seeders/CatalogSeeder.php) · [Demo seeder](backend/database/seeders/DemoSeeder.php) · [Models](backend/app/Models/)

### Services kis API par milti hain

Neeche Laravel ke routes hain. Web aur voice dono order ke liye isi API se baat karte hain. `GET` data parhta hai, `POST` naya record ya action bhejta hai, aur `PATCH` maujooda order mein tabdeeli karta hai. [Poori route list](backend/routes/api.php)

| Laravel route | Kaun istemal karta hai aur kyun |
|---|---|
| `GET /api/storefront/products` aur `GET /api/storefront/categories` | Store listing aur categories dikhane ke liye. |
| `POST /api/storefront/orders` | Next.js checkout validated COD order banwane ke liye. |
| `GET /api/dashboard/orders/<id>` | Merchant screen aur Python dono isi order ki detail parhte hain. |
| `PATCH /api/dashboard/orders/<id>/status` | Dashboard ka manual button aur voice agent final faisla save karte hain. |
| `POST /api/dashboard/orders/<id>/calls` | Python finished call ka transcript aur optional WAV upload karta hai. |
| `GET /api/dashboard/calls/<id>/recording` | Next.js signed-in merchant ke liye private recording stream karta hai. |

### Status aur hold ka matlab

- `pending` mein faisla baqi hai. `confirmed` mein order manzoor hai. `cancelled` mein order mansookh hai. **Hold** ek alag nishan hai. Ek hi order pending aur held dono ho sakta hai.
- **Calls due** ka matlab `next_call_at` ka waqt aa gaya hai. Dukandaar dashboard se call shuru karta hai. Mobile network par khud number milane ke liye alag telephony integration darkar hai.
- Customer ke teen pichhle failed orders par agla pending order hold par aa sakta hai. Cancelled order, wrong-number call ya poore attempts ke baad bhi pending order is hisaab mein aa sakta hai. Manual block bhi khule aur naye pending orders ko hold karta hai. Pehle se held order ko release karna alag action hai.
- Dashboard mein return shipping ki bachat **andaza** hai. Formula cancelled orders ki tadaad × configured cost per parcel hai. Default Rs 500 hai. Misal ke taur par 4 cancellations par Rs 2,000 dikhte hain.

[Order rules](backend/config/orvello.php) · [Customer rules](backend/app/Services/CustomerService.php) · [Order statistics](backend/app/Services/OrderStatsService.php) · [Analytics](backend/app/Services/AnalyticsService.php)

## WhatsApp par order kaise confirm hota hai

Checkout pehle order save karta hai. Agar GREEN-API configured hai to eligible order ke liye Laravel summary, delivery address ke saath confirm/cancel ka sawal, aur details update karne ki instructions queue karta hai. Alag `php artisan whatsapp:run` worker queued messages bhejta hai, provider se replies parhta hai aur reminders dekhta hai. Chat mein `queued` ka matlab message abhi bhejne ki baari mein hai. Is copy mein driver `greenapi` select hai. [Worker](backend/app/Console/Commands/WhatsAppRun.php) · [Provider connection](backend/app/Services/WhatsApp/GreenApiGateway.php)

- `1` ya `haan` se pending order confirm, `2` ya `cancel` se cancel hota hai. Yeh alfaaz PHP ke rules pehchante hain. Ek hi chat ke kai orders hon to reply sab se naye pending order se jorta hai, warna sab se naye order se.
- Customer `UPDATE` ke neeche `Address: ...`, `City: ...` ya `Phone: ...` de sakta hai. Sahih update ke baad summary aur naya pata isi chat mein dobara aata hai. Ghair-wazeh reply mein system wazahat mangta hai.
- Default timing mein 15 minute tak jawab na aye to worker reminder queue karta hai. Aam tor par us reminder ke 30 minute baad call due hoti hai. Phir agar **ki gayi call** par faisla na ho, pehle attempt ke 30 minute aur doosre ke 120 minute baad retry due hoti hai. Teesri undecided call par default rule order hold karta hai. `wrong_number` par automatic retry schedule ruk jata hai.

[Message text](backend/app/Services/WhatsApp/WhatsAppTexts.php) · [Reply samajhne ke rules](backend/app/Services/WhatsApp/CustomerReply.php) · [Message lifecycle](backend/app/Services/WhatsApp/WhatsAppService.php) · [Call retries](backend/app/Services/CallService.php)

## Browser wali AI call andar se kaise chalti hai

1. Dukandaar order par **Start AI call** dabata hai aur English ya Urdu chun sakta hai. Next.js session aur hold check karta hai. Python token check karke Laravel se isi order ke items, total aur delivery details lata hai. [Dashboard action](orvello/src/app/dashboard/actions.ts) · [Voice entry point](voice/app/main.py)
2. Browser mic ki awaaz ko 16 kHz mono PCM ke 20 millisecond wale packets mein bhejta hai. Taqreeban ek second ki khamoshi par customer ki baari poori hoti hai. Agar customer agent ke darmiyan bol de to playback ruk sakta hai. [Mic aur playback](orvello/src/components/dashboard/ai-call/use-voice-call.ts) · [Audio worklet](orvello/public/worklets/pcm-capture.js)
3. **STT** yaani speech-to-text awaaz ko alfaaz banata hai. `auto` mode mein pehle local faster-whisper ki koshish hoti hai. Local engine na chale aur Groq key ho to cloud Whisper istemal ho sakta hai. Is copy mein local model `small` aur Groq STT model `whisper-large-v3` select hain. [stt.py](voice/app/stt.py)
4. **Analyzer** alfaaz ka matlab nikalta hai, misal ke taur par confirm, cancel, address change ya callback. Is copy mein `GROQ_MODEL` ki setting `openai/gpt-oss-20b` hai. Jab Groq istemal ho, use order ki details aur customer ka jawab milta hai. Key na ho ya analysis fail ho to keyword rules kaam lete hain. **Graph** tay karta hai ab kya karna hai. Greeting mein qeemat aur pata order ke fields se bhare jaate hain. [analyzer.py](voice/app/agent/analyzer.py) · [graph.py](voice/app/agent/graph.py) · [English aur Urdu script](voice/app/agent/script.py)
5. **TTS** yaani text-to-speech ElevenLabs ko bolne wala jumla deta hai aur audio browser mein chalti hai. Is copy mein model `eleven_flash_v2_5` select hai. TTS ke liye key aur voice ID dono chahiye. Inke baghair replies text mein milte hain. Urdu mein raqam ko alfaaz mein bolne ke liye alag helper hai. [tts.py](voice/app/tts.py) · [Urdu numbers](voice/app/agent/urdu_numbers.py)
6. `confirmed` ya `cancelled` par Python Laravel mein order status update karta hai. Call khatam hone par **doosri request** transcript, waqt, outcome aur optional audio save karti hai. Is liye call ki history aur order status do alag cheezein check ki ja sakti hain. Default recording stereo WAV hai, customer baayein aur agent daayein channel par. [Session aur saving](voice/app/session.py) · [Laravel client](voice/app/orvello.py) · [Recorder](voice/app/recorder.py)

| Customer ki baat | Agent ka agla qadam |
|---|---|
| “Haan, theek hai” | Order confirm karta hai. |
| “Nahin” jab order aur pata dono poochhe gaye hon | Poochta hai order cancel karna hai ya address badalna hai. “Cancel kar do” saaf cancellation hai. |
| “Pata badalna hai” | Naya pata leta hai, dohra kar tasdeeq karta hai, phir order ke saath save karta hai. Phone badalne ke liye website ka contact batata hai. |
| “Baad mein call karein” | Call ka outcome `callback` hota hai. Laravel retry ka waqt nikalta hai. |
| “Maine order nahin diya” | `wrong_number` call outcome hota hai. Yeh order ko khud cancelled karne se alag hai. |
| Do martaba jawab samajh na aaye | Call `unreachable` ho sakti hai. |

## Kis change ke liye kaunsi file kholein

| Aap kya badalna chahte hain | Kahan se shuru karein | Kya mila kar dekhein |
|---|---|---|
| Store ka naam, contact ya rang | [Store settings](orvello/src/lib/store.ts), [CSS](orvello/src/app/globals.css), [layout aur page title](orvello/src/app/layout.tsx) | Poora rename ho to `Noor Lifestyle` project mein dhoondein. WhatsApp ka `ORVELLO_STORE_NAME` aur voice ke `STORE_NAME` / `STORE_NAME_SPOKEN_UR` bhi hain. |
| Product, price ya photo | [Catalog seeder](backend/database/seeders/CatalogSeeder.php), [photos](orvello/public/img/products/) | Chalti app DB se parhti hai. Sirf seeder edit karne se existing DB update nahin hota. Local demo par `php artisan db:seed --class=CatalogSeeder` matching slugs ko update karta hai. |
| Delivery charge ya free-delivery limit | [Backend billing](backend/config/orvello.php), [cart preview](orvello/src/lib/store.ts) | [Voice policy](voice/app/agent/analyzer.py) aur [store header](orvello/src/components/store/header.tsx) ka jumla bhi milayein. |
| Checkout mein naya field | [Checkout form](<orvello/src/app/(store)/checkout/page.tsx>), [Next.js route](orvello/src/app/api/orders/route.ts), [PHP validation](backend/app/Http/Requests/Storefront/StoreOrderRequest.php) | Aage `api.ts` ka request type, migration, Order model, OrderService aur dashboard resource/type/display bhi dekhein. Neeche misaal hai. |
| WhatsApp ka jumla ya customer ka naya lafz | [WhatsAppTexts.php](backend/app/Services/WhatsApp/WhatsAppTexts.php), [CustomerReply.php](backend/app/Services/WhatsApp/CustomerReply.php) | [WhatsAppTest.php](backend/tests/Feature/WhatsAppTest.php) mein misaali reply ka expected result dekhein. |
| Agent ki greeting, awaaz ya faisla | [script.py](voice/app/agent/script.py), [settings](voice/app/config.py), [graph.py](voice/app/agent/graph.py) | Greeting ke liye script, awaaz ke liye ElevenLabs voice ID, customer ka matlab samajhne ke liye [analyzer.py](voice/app/agent/analyzer.py). |
| Reminder delay, retry count ya risk limit | [Business rules](backend/config/orvello.php), [CallService](backend/app/Services/CallService.php), [CustomerService](backend/app/Services/CustomerService.php) | Attempts badlein to retry delays ki list aur [frontend par dikhne wali limit](orvello/src/lib/calls.ts) bhi milayein. |
| Dashboard chart ya KPI | [Analytics](backend/app/Services/AnalyticsService.php), [overview statistics](backend/app/Services/OrderStatsService.php), [chart component](orvello/src/components/dashboard/analytics-charts.tsx) | Formula backend mein, label aur chart frontend mein. Naya response field ho to [types.ts](orvello/src/lib/types.ts) bhi update karein. |
| Real number par automatic phone call | [Browser audio](orvello/src/components/dashboard/ai-call/use-voice-call.ts), [voice entry point](voice/app/main.py), [call schedule](backend/app/Services/CallService.php) | Is feature ko phone provider, due order par dial shuru karne wala process aur call audio ko voice service se jorne wala code chahiye. |

**Misaal 1 — free delivery Rs 4,000 karni hai.** Laravel mein `shipping.free_from` aur store mein `FREE_SHIPPING_FROM` ko `4000` karein. Voice analyzer aur customer-facing text mein nayi boundary milayein. Phir Rs 3,999 ke subtotal par Rs 250 shipping, aur Rs 4,000 par Rs 0 check karein. Cart ka andaza, final receipt aur agent ka jawab teeno aik hi policy batane chahiye. Maujooda code mein Rs 3,000 **par bhi** free hai, jabke header aur agent ki policy mein “over” likha hai.

**Misaal 2 — delivery instructions ko order tak le jana hai.** Pehle dekhein ke maujooda optional `notes` hi kaafi hai. Checkout mein `name="notes"` dhoondein aur usay Next route, Laravel validator, `OrderService::place()` aur order resource tak follow karein. Agar naya alag field zaroori ho, isi raahe par field add karein, existing orders ke liye nullable column ki **nayi migration** banayein aur merchant ki order-detail screen par dikhayein. Ek purana order aur ek naya order dono khol kar dekhein.

## Windows par project chalana

Asal project folder `D:\Calling_Automation\Calling_Automation` hai. Iske andar `backend`, `orvello` aur `voice` saath saath hain. Alag services ko alag PowerShell terminals mein chalayein. Store aur dashboard ke liye shuru mein sirf MySQL, Laravel aur Next.js chahiye. Voice tab shamil karein jab call ka hissa dekhna ho.

**Database ki pehli setup.** Is copy mein `backend/.env` MySQL ko `127.0.0.1:3307` par aur database `orvello` ko select karti hai. Pehle apna MySQL Server start karein. Agar aap ke MySQL ka port `3306` hai to `backend/.env` mein `DB_PORT=3306` karein. Usi file ka DB username aur password aap ke apne MySQL account se milna chahiye.

Nayi local dukaan ke liye neeche dono commands ek baar chalayein. Pehli migrations se tables banati hai. Agar `orvello` database abhi bana nahin aur Laravel usay banane ka poochhe, `yes` dein. MySQL account ke paas database banane ki permission honi chahiye. Doosri command 5 categories aur 15 products ka catalog daalti hai. Agar demo orders aur call history bhi chahiye to dono commands ki jagah `php artisan migrate --seed` chala sakte hain.

```powershell
cd D:\Calling_Automation\Calling_Automation\backend
php artisan migrate
php artisan db:seed --class=CatalogSeeder
```

**Laravel ki roz ki startup.** Pehle terminal mein yeh chalayein aur terminal khula rakhein.

```powershell
cd D:\Calling_Automation\Calling_Automation\backend
php artisan serve --host=127.0.0.1 --port=8000
```

**Store aur dashboard.** Doosre terminal mein yeh chalayein. Browser mein [dukaan](http://localhost:3000) ya [dashboard](http://localhost:3000/dashboard) kholein. Production build product pages banate waqt bhi Laravel se catalog mangta hai.

```powershell
cd D:\Calling_Automation\Calling_Automation\orvello
npm.cmd run dev
```

**Voice service.** Is machine par `voice/.venv` ka Python path theek hai aur libraries installed hain. AI call chahiye ho to teesre terminal mein seedha isi environment ke Python se Uvicorn chalayein.

```powershell
cd D:\Calling_Automation\Calling_Automation\voice
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

[Voice health](http://127.0.0.1:8001/health) mein `stt.ready` speech recognition ki tayyari, `llm` active analyzer aur `tts` voice output ki configuration batate hain. Local Whisper model ko pehli baar download ki zaroorat ho sakti hai. WhatsApp ke **asal outgoing messages** ke liye alag backend process `php artisan whatsapp:run` hai. Sirf interface seekhne ke liye test database aur `WHATSAPP_DRIVER=off` istemal kar sakte hain.

**Fresh copy ke liye.** PHP 8.2+ project requirement hai, installed Next package ko Node 20.9+ chahiye aur voice README Python 3.11+ batata hai. Kisi doosri machine par agar libraries saath na hon to `backend` mein `composer install` aur `orvello` mein `npm.cmd ci` chalayein. `voice` mein `python -m venv .venv` ke baad `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` chalayein. Nayi setup mein `.env.example` ko sirf missing config file banane ke liye use karein. Naye Laravel environment mein `php artisan key:generate` app key banata hai. [Backend setup](backend/README.md) · [Web setup](orvello/README.md) · [Voice setup](voice/README.md)

| Config file | Kin settings ka aapas mein milna zaroori hai |
|---|---|
| `backend/.env` | `DB_*` MySQL se jorte hain. `ORVELLO_DASHBOARD_TOKEN` ki value teenon services mein aik honi chahiye. WhatsApp ke liye driver, GREEN-API instance, URL aur token hain. |
| `orvello/.env.local` | `ORVELLO_API_URL` Laravel ke `/api` par, `VOICE_WS_URL` Python ke `/ws/call` par jata hai. `VOICE_CALL_SECRET` Python ke `CALL_TOKEN_SECRET` se milta hai. Merchant sign-in ke liye `DEMO_EMAIL`, `DEMO_PASSWORD`, `SESSION_SECRET` hain. |
| `voice/.env` | Laravel URL/token aur call secret ke saath `ALLOWED_ORIGINS`, `STT_PROVIDER`, `GROQ_API_KEY`, `ELEVENLABS_API_KEY` aur `ELEVENLABS_VOICE_ID`. `CALL_LANGUAGE` opening default aur `CUSTOMER_LANGUAGE` jawab ki language control karte hain. |

## Tests aur masla dhoondne ka tareeqa

| Agar yeh nazar aaye | Pehla check |
|---|---|
| Website khulti hai lekin products load nahin hote | MySQL, Laravel aur `ORVELLO_API_URL` dekhein. Public [catalog endpoint](http://127.0.0.1:8000/api/storefront/products) browser mein khol kar website aur API ka masla alag kar sakte hain. |
| Dashboard login ho jata hai lekin orders par access error hai | Login cookie aur Laravel API access alag hain. Frontend aur backend ka `ORVELLO_DASHBOARD_TOKEN` milayein. |
| Order save ho gaya lekin WhatsApp nahin aaya | Order held to nahin, worker chal raha hai, aur dashboard chat mein message `queued`, `sent` ya `failed` hai, yeh dekhein. |
| Call start nahin hoti ya transcript aata hai lekin agent sunai nahin deta | Browser ki mic permission, held status, voice health, `VOICE_WS_URL` aur matching call secret dekhein. Text aa raha ho to TTS key, voice ID aur playback check karein. |
| “Could not find driver” backend tests mein | CLI PHP mein `pdo_sqlite` chahiye. Is machine ki default PHP settings mein MySQL driver enabled hai aur SQLite DLL alag se maujood hai. |
| Project ko doosre computer par le jaane ke baad `.venv` purana path dhoondti hai | Nayi machine par fresh setup ke commands se environment banayein. Windows virtual environment us computer ke Python ka path rakhta hai. |

**Is copy ke local results.** Laravel ke **55 tests aur 302 assertions** pass hue. Voice ke **84 tests** pass hue, saath LangSmith dependency ki 13 deprecation warnings aayin. Frontend ka ESLint aur TypeScript type-check dono pass hue. Laravel ko in-memory SQLite ke saath aur voice ko fake speech, model aur backend services ke saath check kiya gaya. Voice tests chalane ke liye machine ka Python aur supplied packages use hue. Live MySQL checkout, real WhatsApp delivery, production build aur asli mic/provider call is verification ka hissa nahin the.

| Dobara check karna ho | Folder aur command |
|---|---|
| PHP order, call tracking, receipt, WhatsApp aur demo rules | `backend` mein `php artisan test` jab CLI mein SQLite driver enabled ho. [Feature tests](backend/tests/Feature/) |
| Python conversation, WebSocket, STT handling, numbers aur recording | `voice` mein `.\.venv\Scripts\python.exe -m pytest -q`. [Voice tests](voice/tests/) |
| Web code | `orvello` mein `npm.cmd run lint` aur `node node_modules/typescript/bin/tsc --noEmit --incremental false`. |

**Isi Windows copy par PHP tests.** Agar default CLI mein SQLite enabled na ho, yeh commands bundled DLLs ko sirf is test run ke liye load karti hain. `phpunit.xml` database ko memory aur WhatsApp driver ko off rakhta hai.

```powershell
cd D:\Calling_Automation\Calling_Automation\backend
$phpBin = (Get-Command php.exe | Select-Object -First 1).Source
$extPath = Join-Path (Split-Path $phpBin) 'ext'
php -d "extension_dir=$extPath" -d extension=pdo_sqlite -d extension=sqlite3 vendor/bin/phpunit --do-not-cache-result
```

**Source code kahan edit karein.** Apna app code `orvello/src`, `orvello/public`, `backend/app`, `backend/config`, `backend/database` aur `voice/app` mein milega. `node_modules`, `vendor` aur `.venv` installed libraries hain. `.next`, `.pytest_cache` aur `__pycache__` build/test output hain. Laravel ke `resources` aur Vite files framework ke apne assets hain. Noor Lifestyle ki screen badalne ke liye `orvello` kholein. Agli frontend edit se pehle is version ki local Next.js instructions dekhein. [orvello/AGENTS.md](orvello/AGENTS.md)

**Demo reset ka asar.** `php artisan demo:reset` demo records ko replace karta hai. Iska `--all` option manually banaye hue orders aur recordings bhi delete karta hai. `voice/scripts/smoke_call.py` configured Laravel order par call-history likhta hai. Sirf conversation ka rule samajhne ke liye pehle [conversation tests](voice/tests/test_conversation.py) ya [fake WebSocket call](voice/tests/test_call_socket.py) kholein.
