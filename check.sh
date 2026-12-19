#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ref=refs/remotes/origin/hw-03
if ! git rev-parse --verify -q "$ref" >/dev/null; then
  echo "Для проверки SQL выполните git fetch origin hw-03:refs/remotes/origin/hw-03"
  exit 1
fi
docker info >/dev/null
project="oischeck$(date +%s)$$"
file="$PWD/$project.yaml"
sed -E 's/env_file: .env$/env_file: .env.example/; /^    (container_name|ports):/d; /^      - "[0-9]+:[0-9]+"/d; /image: web-ois-/d; /- .\/db:/d' compose.yaml > "$file"
dc(){ docker compose --env-file .env.example --project-directory "$PWD" -f "$file" -p "$project" "$@"; }
cleanup(){ dc down -v --rmi local; rm -f "$file"; }
trap cleanup EXIT
dc up -d --wait db
dc exec -T db createdb -U webois sqltest
sql(){ dc exec -T db psql -XqAt -v ON_ERROR_STOP=1 -U webois -d sqltest; }
for name in schema seed; do git show "$ref:db/$name.sql" | sql; done
echo "INSERT INTO rooms(name,building,capacity) VALUES ('Пустая','А',20);" | sql
rows=$(git show "$ref:db/queries.sql" | sql)
echo "$rows"
for row in 'Ауд. 214|4.75' 'Ауд. 101|4.00' 'Коворкинг|2.00' 'Пустая|0.00'; do grep -Fx "$row" <<< "$rows"; done
dc build api web
dc run --rm --no-deps api alembic upgrade head
dc run --rm --no-deps api python -m app.seed
dc up -d api web
dc exec -T web node --input-type=module <<'JS'
import assert from 'node:assert/strict'
import {setTimeout as sleep} from 'node:timers/promises'
const api='http://api:8000/api'
async function ready(url,match){
 for(let i=0;i<60;i++){
 try{const r=await fetch(url,{signal:AbortSignal.timeout(5000)});if(r.ok&&(await r.text()).includes(match))return}catch{}
 await sleep(1500)
 }
 throw Error(url)
}
await ready(api+'/events','items')
await ready('http://127.0.0.1:3000/','Яндекса')
console.log('OK API + Nuxt')
const user={email:'demo@example.org',password:crypto.randomUUID()}
async function post(path,data){
 const r=await fetch(api+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)})
 assert.equal(r.status,201,path);return r
}
await post('/auth/register',{...user,full_name:'Тест Проверки'})
const login=await post('/auth/login',user)
const headers={cookie:login.headers.get('set-cookie').split(';')[0]}
assert.equal((await (await fetch(api+'/auth/me',{headers})).json()).email,user.email)
console.log('OK регистрация и вход')
const stream=await fetch(api+'/live/seats',{signal:AbortSignal.timeout(30000)})
const reader=stream.body.pipeThrough(new TextDecoderStream()).getReader()
let buf=''
async function read(){
 while(!/\r?\n\r?\n/.test(buf)){const {value,done}=await reader.read();assert(!done);buf+=value}
 const chunk=buf.split(/\r?\n\r?\n/)[0];buf=buf.slice(chunk.length).trimStart()
 const data=chunk.match(/^data: *(.*)$/m);return data?JSON.parse(data[1]):read()
}
const item=(await read()).find(x=>x.status==='published'&&x.free_seats>0)
const r=await fetch(api+'/events/'+item.event_id+'/registrations',{method:'POST',headers})
assert.equal(r.status,201)
const next=await read()
assert.equal(next.event_id,item.event_id);assert.equal(next.free_seats,item.free_seats-1)
await reader.cancel()
console.log('OK SSE, число мест уменьшилось на 1')
JS
echo 'Проверки пройдены'
