const fs=require('fs'),vm=require('vm'),assert=require('assert');
const j=fs.readFileSync('member-tree/static/app.js','utf8');
const css=fs.readFileSync('member-tree/static/style.css','utf8');
const h=fs.readFileSync('member-tree/static/index.html','utf8');
assert(j.includes('let v12MealMarkersOn=false;'),'meal rings must be OFF by default');
assert(!j.includes('let v12MealMarkersOn=true;'));
assert(h.includes('id="mealTreeBtn" aria-pressed="false"'),'button initial aria-pressed must be false');
assert(h.includes('🍱 显示加餐标记</button>'));
assert(j.includes("el('mealTreeBtn').onclick=()=>{v12MealMarkersOn=!v12MealMarkersOn;render()}"),'click to turn meal rings on/off');
assert(j.includes("el('mealTreeBtn').setAttribute('aria-pressed',String(v12MealMarkersOn))"));
assert(j.includes('if(v12MealMarkersOn)v12MealDecorateCard(card,x)'), 'DOM meal circles are opt-in');
assert(j.includes('if(v12MealMarkersOn)v12MealDecorateSvg(group,m,cardW,cardH)'), 'SVG meal circles are opt-in');
const f=j.match(/function v22IsDeadMember\(m\)\{\s*return [^\n]+;\s*\}/);
assert(f,'dead member balance function missing');
const isDead=vm.runInNewContext('('+f[0]+')');
for(const [v,expected] of [[0,true],[1,true],[9999,true],[10000,false],[10001,false],[500000,false],[-1,true],['9999',true],['10000',false],[NaN,false],[Infinity,false]]){
 assert.strictEqual(isDead({balance_cents:v}),expected,'cents boundary '+v);
}
assert.strictEqual(isDead(null),false);
assert(j.includes("if(v22IsDeadMember(x))card.classList.add('v22-dead-node')"),'normal/compact cards');
assert(j.includes("if(v22IsDeadMember(m))group.classList.add('v22-dead-node')"),'branch SVG');
assert(j.includes("class:'v22-dead-strike'"),'SVG horizontal strike');
assert(j.includes('if(v22IsDeadMember(member)){'),'PNG export horizontal strike');
assert(css.includes('.member.v22-dead-node::after'),'DOM line');
assert(css.includes('.branch-node.v22-dead-node .v22-dead-strike'),'SVG line');
assert(!j.includes("members=members.filter(x=>!v22IsDeadMember(x))"),'must not filter dead nodes');
console.log('PASS V22 opt-in meal toggle, accessible state, 100 yuan boundary, DOM/SVG/PNG lines, no member removal');
