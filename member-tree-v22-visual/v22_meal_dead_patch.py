"""V22 only: opt-in meal circles + visual death line for own balance < 100 yuan.
Never modify database, API, roster, amounts, history, exports or other services.
"""
from pathlib import Path
js_path=Path("member-tree/static/app.js")
css_path=Path("member-tree/static/style.css")
html_path=Path("member-tree/static/index.html")
j=js_path.read_text(encoding="utf-8")
css=css_path.read_text(encoding="utf-8")
h=html_path.read_text(encoding="utf-8")
def change(s,old,new,label):
    matches=s.count(old)
    assert matches==1, f"{label}: expected one exact source anchor, found {matches}"
    return s.replace(old,new,1)

# Default is hidden on each new page load; the pre-existing button still toggles.
j=change(j,"let v12MealMarkersOn=true;","let v12MealMarkersOn=false;","default meal off")
j=change(j,
    "let v12MealSubsidyDates={};",
    """let v12MealSubsidyDates={};
// Visual only. Backend stores cents, so 100 yuan means precisely 10000 cents.
function v22IsDeadMember(m){
 return !!m && Number.isFinite(Number(m.balance_cents)) && Number(m.balance_cents)<10000;
}""",
    "low balance rule")
j=change(j,
    "card.dataset.memberId=x.id;if(v12MealMarkersOn)v12MealDecorateCard(card,x);",
    "card.dataset.memberId=x.id;if(v22IsDeadMember(x))card.classList.add('v22-dead-node');if(v12MealMarkersOn)v12MealDecorateCard(card,x);",
    "normal and compact tree card")
j=change(j,
    "group.append(svgEl('rect',{x:0,y:0,width:cardW,height:cardH,rx:compactMode?7:12}));if(v12MealMarkersOn)v12MealDecorateSvg(group,m,cardW,cardH);",
    "if(v22IsDeadMember(m))group.classList.add('v22-dead-node');group.append(svgEl('rect',{x:0,y:0,width:cardW,height:cardH,rx:compactMode?7:12}));if(v12MealMarkersOn)v12MealDecorateSvg(group,m,cardW,cardH);",
    "SVG branch class")
j=change(j,
    "viewport.append(group)",
    """if(v22IsDeadMember(m)){
    // A horizontal line over the card, regardless of zoom/compact mode.
    // No node is removed and no original data is changed.
    group.append(svgEl('line',{x1:9,y1:cardH/2,x2:cardW-9,y2:cardH/2,class:'v22-dead-strike','aria-hidden':'true','pointer-events':'none'}));
    group.append(svgEl('title',{},'余额低于100元：死亡标记（会员仍保留）'));
   }
   viewport.append(group)""",
    "SVG strike after member details")
j=change(j,
    "c.fillStyle='#526782';c.fillText('备注 '+label(member.remark||'—',24),x+10,y+98);",
    """c.fillStyle='#526782';c.fillText('备注 '+label(member.remark||'—',24),x+10,y+98);
     if(v22IsDeadMember(member)){
      c.save();c.strokeStyle='#475569';c.lineWidth=4;c.beginPath();
      c.moveTo(x+9,y+cardH/2);c.lineTo(x+cardW-9,y+cardH/2);c.stroke();c.restore();
     }""",
    "exported tree picture strike")
j=change(j,
    "el('mealTreeBtn').textContent=v12MealMarkersOn?'关闭加餐标记':'🍱 显示加餐标记';",
    "el('mealTreeBtn').textContent=v12MealMarkersOn?'关闭加餐标记':'🍱 显示加餐标记';el('mealTreeBtn').setAttribute('aria-pressed',String(v12MealMarkersOn));",
    "button reflects off/on state")
css += """
/* V22: visible dead-account slash is display-only; never hide or delete tree nodes.
   All amounts are cents: own balance < 100 yuan (10000 cents) is marked. */
.member.v22-dead-node{position:relative}
.member.v22-dead-node::after{
 content:'';position:absolute;left:7px;right:7px;top:50%;
 border-top:4px solid #475569;opacity:.95;z-index:12;
 transform:translateY(-50%);pointer-events:none;
}
.branch-canvas .branch-node.v22-dead-node .v22-dead-strike{
 stroke:#475569;stroke-width:4px;stroke-linecap:round;opacity:.95;pointer-events:none;
}
"""
h=change(h,
         'id="mealTreeBtn" aria-pressed="true"',
         'id="mealTreeBtn" aria-pressed="false"',
         "meal button accessibility")
h=change(h,
         '🍱 关闭加餐标记</button>',
         '🍱 显示加餐标记</button>',
         "initial button display")
js_path.write_text(j,encoding="utf-8")
css_path.write_text(css,encoding="utf-8")
html_path.write_text(h,encoding="utf-8")
print("V22 visual-only patch applied; meal circles opt-in; own balance <100 yuan struck across both tree views and PNG")
