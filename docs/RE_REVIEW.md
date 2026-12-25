# Order Reconciliation Engine V1.0 独立复评

Agent B，2026-12-23。**五项授权修复通过复验。整体结论 CHANGES_REQUIRED，暂不批准发布。** R-03、R-04 在当前解释器均可复现，涉及金额可传输性和订单身份保持，需要人工决定契约。

## 版本与完整性

根目录 `C:\Users\<USERNAME>\Documents\Codex_Lab\Agents_Lab`。已核阅 AGENTS、PRD、SPEC、PLAN、TASKS、原评审与修复报告，以及业务、测试和性能工具。18 项历史任务已完成，原评审为 CHANGES_REQUIRED。以下为项目文件字节级 SHA-256，排除虚拟环境和版本控制元数据。14 个修复前文件的版本与修复记录一致，仅三项内容改变。修复报告本身另行散列。复评测试前后 15 项一致，唯一交付物为本文。

|路径|修复前|修复后及本次复验|
|---|---|---|
|AGENTS.md|与右列相同|a92384aa23cf193901bb95a6f778a905e146a8d82c55c9bf12306bf204b377c3|
|docs/CONTEXT_ENGINEERING.md|与右列相同|e547fbce53b4c67df26a9bf1af1e0798dd0a74c7b85ae7901ce78de7cc6b9b55|
|docs/PLAN.md|与右列相同|d32693f921a7fd22af2ea43a49bd7f0b1e571baff461f8a768b9e249c587e716|
|docs/PRD.md|与右列相同|c8f4b2ea05fdf203292796b89aa8a38af9586bb822632530ff2715568354c326|
|docs/REVIEW.md|与右列相同|2b0ea88c33788c5a9e2616e3a0f41c758d20e4b4c480c3864c4ac384224e7881|
|docs/REVIEW_FIXES.md|新增|61abaa7a43756ac329ff388434d0b0e033769e888c283faca13fded89ea200f9|
|docs/SPEC.md|与右列相同|df64197534e1b673141ed339267916b3466c8bf236403a51345b8f2fadc3215f|
|docs/TASKS.md|与右列相同|1eab2faf3987c3ee2b7e553f99f61a1f076548f63f11dea3502151083f721c9f|
|experiments/context_scope/AGENTS.md|与右列相同|90ccb254a5fccb92027b06e7e8e8a02c85e47401cd504fc73766d52903d20f1c|
|experiments/context_scope/child/AGENTS.md|与右列相同|843b9ac9405c028b05d95b7c97f8fe137952c2cabd7db24387bb1d62fd556b10|
|experiments/context_scope/child/docs/CONTEXT_ENGINEERING.md|与右列相同|e547fbce53b4c67df26a9bf1af1e0798dd0a74c7b85ae7901ce78de7cc6b9b55|
|src/reconciliation.py|58a3339fb70cd6bd6050bcac306cfdbfd94f4090d52e25e2877fad6078f8e779|fcfe865cb73fdca01b1545287bb40da1538d0da81bd2738f2c2d90a088d72c94|
|tests/benchmark_orders.py|e6be129cac1ce2510093a5e0440f54f3fc9974608328463297aec5ab712228e7|19857690791c298d89051e1a0ad9ff700085d4c87a066a943aab08d846201a4e|
|tests/test_orders.py|1d2ad29abd5658f73c68db307296d6776cc60a41e6dac89ed9dc2e3051c0e28b|e839b16fb089e6c1fb782a0645a5f5220cbfce0863f64302ccbe7de32c89b1a1|
|tests/test_reconciliation.py|与右列相同|3b78fca72ffcdbe7f4e97f9d551e3f139903187b5ee015e5bc8e59f4bdee7fb4|

业务差异限于 src/reconciliation.py 单侧扫描约 67–88 行。原 tests/test_orders.py 内容作为前缀完整保留，新增九个方法分布为整数 2、字符串 3、缺失证据 1、零金额 1、性能契约 2。性能工具修改校验逻辑，run 计时流程保持原样。

## 逐项结论

|编号|级别|状态|独立证据或遗留影响|
|---|---|---|---|
|R-01|HIGH|VERIFIED_FIXED|原生整数投影阻断重载干扰，36 组扩展计算通过|
|R-02|MEDIUM|VERIFIED_FIXED|索引与证据使用原生字符串，8 个不同 ID 保持区分|
|R-03|MEDIUM|SPEC_DECISION_REQUIRED|合法输入的合计仍可能无法编码为 JSON|
|R-04|MEDIUM|SPEC_DECISION_REQUIRED|不同 ID 经标准 JSON 往返仍可能变为相同字符串|
|R-05|MEDIUM|VERIFIED_FIXED|清空缺失证据触发 7 个子用例失败|
|R-06|MEDIUM|VERIFIED_FIXED|14 组零金额配对通过，错计数变异触发 5 个失败|
|R-07|LOW|DEFERRED|src/reconciliation.py 约 337 行统一捕获异常，仍缺内部诊断分类|
|R-08|LOW|VERIFIED_FIXED|三个正常结果通过，41 个错误结果均被拒绝|
|R-09|LOW|DEFERRED|同模块约 165、194、243、252、327 行重复复制和排序的开销保留|
|R-10|INFO|DEFERRED|同模块说明及宽泛字典类型仍有维护成本|

### R-01、R-02 字段语义

保留 isinstance 判定和金额排除 bool 的规则。直接调用 int.__int__、str.__str__ 取得基类值，再做校验与索引。减法返回零的子类在 10 对 3 时得到普通整数总额 10、3，净差和绝对差均为 7。另用带转换、比较、加减及反向运算重载的子类，取 0、1、3、10、2**64+37、10**200 两两组合，再配 4 对 1。逐次核实总额、净差 x−y+3 等于两侧总额之差、绝对差 |x−y|+3 及证据类型，负值和布尔值拒绝。

不可哈希 ID 与伪造字符串、哈希、相等比较的子类交叉配对。001 与 1、x 与 X、预组 é 与 e 加 U+0301、内含空格及非 BMP 字符均保持原码点。非法首尾空白仍在索引 0 报错，重复 X 定位 [1,2]。钩子未触发。输出 ID 和状态均为原生 str，清空一次调用的证据未影响另一次调用或输入附加列表。未验证任意可执行对象或容器子类的安全性。

### R-05、R-06 测试敏感性

tests/test_orders.py 1161–1228 的公开入口断言检查完整问题字典、双向缺失、原索引、金额和状态。仅在测试进程内将 K1/K2 的 MISSING_ORDER 两侧证据设为 None，共改动 26 条，两个偏移用例及五个非法 ID 用例失败。另将五个无合法 ID 场景的异常订单数改成 0，五次均被捕获。两次各运行 69 个方法，均无执行错误或跳过。临时补丁随上下文退出，正常进程全绿。

独立重做 T-017。两端基准均 K1、0、已付款，仅替换 A 的一个字段。ID 用首空白、尾空白、空串、1、None，金额用 -1、1.0、字符串 1、True、False、None，状态用已支付、已付款加尾空格、None。14 组均 ISSUES、完整性假、异常订单 1、四项金额为零。前五组无合法 ID 计 1，A 缺失、B 证据索引 0，纳入 1，排除 A/B 各 1/0，无隔离。其余九组无合法 ID 计 0，隔离 K1，排除 1/1，纳入 0，无缺失。正式断言同时覆盖错误字段、问题分类及总数。

### R-08 校验与计时

tests/benchmark_orders.py 64–134 递归检查精确类型和键集，逐项比对有序证据。逐一删除七个顶层键、添加键、用 False 替代整数、用元组替代列表、破坏分类和交换 B/C 前两条问题等均触发 AssertionError。152–158 行先生成数据，再用 perf_counter 包围公开入口，停止后才校验，无外部序列化计时。

## 离线命令与回归

以下命令退出码均为 0。临时实验使用同一解释器 -B -S -c 在内存运行，退出码 0 表示驱动正常结束，变异失败数另计。附录保留关键命令。

~~~powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -p test_reconciliation.py -v
.\.venv\Scripts\python.exe -B -S -m tests.benchmark_orders
~~~

- 正常 discover 输出 Ran 69 tests in 0.583s，OK。与修复前逐名比对 60/60 保留，新增 9/9 通过。另经 addSubTest 统计 203 次成功，0 跳过、失败或错误。单独运行原单笔文件 3/3，通过全套的签名、精确类型、差额方向、先后校验及异常消息断言。reconcile_amount 实现未变。
- 对照 Q01–Q12 和 D01–D08，未发现新增规则偏移。独立按 ID 重扫分组，以 20261223、1729、20261224 各生成 1500 组，共 4500 组通过。核对输入不变、状态、完整性、隔离及排除范围、金额、异常订单及分类频数和普通 JSON 往返。随机比较不替代逐项证据断言。另验 T-004、六处故障清理和长 ID。
- AST 导入仅标准库和本项目。禁用 site，子进程仅传 SystemRoot 和哈希种子，13、71 各执行 69 项通过，嵌套 17、953。进程审计钩子监测网络、DNS、HTTP 和 SQLite 连接，命中 0。场景 C 输入不变，两次结果排序键 JSON SHA-256 均为 cdf2d52235cccc4e7559847131a4450632e4ce62e12d84e1d5e0931854b3b64e。未见新增业务文件写入或服务依赖。未做系统级断网或真实服务验证。

## 独立性能复测

Windows 10.0 build 26300，Python 3.13.14，i7-1355U，12 逻辑处理器，物理内存 16849256448 字节。串行独立运行，无其他并行评审测试，无法保证操作系统独占。每侧一万笔，每组预热一次通过，正式各五次均 verified。以下单位为秒，按每组最大值判定，均低于 5 秒。

|组|1|2|3|4|5|最小|中位|均值|最大|
|---|---|---|---|---|---|---|---|---|---|
| A | 0.061219600 | 0.035146400 | 0.026890100 | 0.025257200 | 0.026122800 | 0.025257200 | 0.026890100 | 0.034927220 | 0.061219600 |
| B | 0.054186300 | 0.050811900 | 0.064935100 | 0.052072200 | 0.059022700 | 0.050811900 | 0.054186300 | 0.056205640 | 0.064935100 |
| C | 0.054285100 | 0.059430300 | 0.053104400 | 0.063506600 | 0.085587100 | 0.053104400 | 0.059430300 | 0.063182700 | 0.085587100 |

A 全相同 PASS，纳入 10000，无问题，两差为零。B 不相交 ISSUES，纳入 20000，问题 20000，净差 0，绝对差 20000。C 全部双差异 ISSUES，纳入 10000，问题 20000，净差 -10000，绝对差 10000。结果仅代表规定数据和本机。

## 人工决策与发布边界

1. R-03。当前十进制转换限制 4300 位。两侧各两个不同 ID，每笔 5×10**4299，输入可以序列化，结果 PASS，总额 10**4300，json.dumps 抛 ValueError。需决定如何表达任意精度整数，或是否限定单笔和派生汇总范围并规定越界处理。未修改全局设置。
2. R-04。U+D83D 与 U+DE00 两码点串及单码点 U+1F600 在 Python 中为两个 ID，默认 JSON 往返后只剩一个不同值，严格 UTF-8 直接编码代理码点失败。需决定允许的码点范围或保真传输方案及错误语义。未更改 Unicode 规则。

本轮未发现新增缺陷。以上两项仍影响 Q11 的消费端契约，在人工确定规则并验证跨端保真前，维持 CHANGES_REQUIRED。五项修复验收通过不构成发布批准。

## 附录　临时命令

以下各段独立执行。参考计算列出首个种子，其余两次仅替换 Random 参数。

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import sys, json, itertools
from src.reconciliation import reconcile_orders as rec
def row(k,v,t='已付款'):return dict(order_id=k,amount=v,status=t)
class Units(int):
 def __sub__(self,o): return 0
calls=[]
class Misleading(int):
 def lie(self,*args):
  calls.append(1)
  return -123
 __int__=__index__=__abs__=__add__=__radd__=__sub__=__rsub__=lie
 def compare(self,*args):
  calls.append(2)
  return False
 __eq__=__ne__=__ge__=__lt__=__bool__=compare
m=rec([row('K',Units(10))],[row('K',3)])['summary']
print('R01',m)
assert (m['total_a'],m['total_b'],m['net_difference'],m['absolute_difference'])==(10,3,7,7)
pool=[0,1,3,10,2**64+37,10**200]
for x,y in itertools.product(pool,repeat=2):
 a=[row('x',Misleading(x)),row('y',Misleading(4))]
 b=[row('y',Misleading(1)),row('x',Misleading(y))]
 r=rec(a,b)
 s=r['summary']
 assert (s['total_a'],s['total_b'],s['net_difference'],s['absolute_difference'])==(x+4,y+1,x-y+3,abs(x-y)+3)
 assert s['net_difference']==s['total_a']-s['total_b'] and s['absolute_difference']>=abs(s['net_difference'])
 assert len(r['issues'])==1+(x!=y)
 assert all(type(v) is int for k,v in s.items() if k!='problem_counts')
 assert all(type(i[side]['amount']) is int for i in r['issues'] for side in ('a','b'))
for val in (Misleading(-8),True,False):
 r=rec([row('x',val)],[row('x',1)])
 assert [i['code'] for i in r['issues']]==['INVALID_AMOUNT'] and r['scope']['isolated_ids']==['x']
assert not calls
print('R01 36 pairs + 3 invalid OK')
class Mask(str):
 def forged(self,*args):
  calls.append(3)
  return 'forged'
 def equal(self,*args):
  calls.append(4)
  return True
 def hashing(self):
  calls.append(5)
  return 1
 __str__=strip=casefold=forged
 __eq__=__ne__=equal
 __hash__=hashing
class NoHash(Mask): __hash__=None
values=['001','1','x','X','é','e'+chr(769),'A A',chr(0x1F600)]
a=[]
for k in values:
 label=NoHash(k);label.tags=[]
 status=Mask('待付款');status.tags=[]
 a.append(row(label,7,status))
b=[row(Mask(k),7,Mask('待付款')) for k in reversed(values)]
r=rec(a,b)
assert r['status']=='PASS' and r['summary']['included_orders']==8
r=rec(a,[]);r2=rec(a,[])
assert [i['order_id'] for i in r['issues']]==sorted(values)
assert all(type(i['order_id']) is str and type(i['a']['status']) is str and i['a']['status']=='待付款' for i in r['issues'])
r['issues'][0]['a'].clear()
assert r2==rec(a,[]) and all(not item['order_id'].tags and not item['status'].tags for item in a)
r=rec([row(Mask(' X'),4,Mask('待付款 ')),row(Mask('X'),3),row(NoHash('X'),2)],[])
assert [i['code'] for i in r['issues']]==['DUPLICATE_ID','INVALID_ID','INVALID_STATUS']
assert [i['indices'] for i in r['issues']]==[[1,2],[0],[0]]
assert not calls
print('R02 exact keys 8, attachments, unhashable, status, positions, hooks OK')"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import sys,json
from src.reconciliation import reconcile_orders as rec
paid=chr(0x5df2)+chr(0x4ed8)+chr(0x6b3e)
def row(k,n=1): return dict(order_id=k,amount=n,status=paid)
n=sys.get_int_max_str_digits()
print('digits limit',n)
if n:
 a=[row('a',5*10**(n-1)),row('b',5*10**(n-1))]
 print('input json OK',len(json.dumps(a)))
 r=rec(a,a)
 print('big result',r['status'],r['summary']['total_a']==10**n)
 try: json.dumps(r)
 except ValueError as e: print('JSON',type(e).__name__)
a=[row(chr(0xd83d)+chr(0xde00)),row(chr(0x1f600))]
r=rec(a,[])
def distinct(r):return len(set(i['order_id'] for i in r['issues']))
print('ids before/after',distinct(r),distinct(json.loads(json.dumps(r))))
try: json.dumps(r,ensure_ascii=False).encode('utf8')
except UnicodeEncodeError: print('utf8 encoding rejected')
"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import unittest
from unittest.mock import patch
import src.reconciliation as api
real=api.reconcile_orders
import sys
suite=unittest.defaultTestLoader.discover('tests')
changed=[]
def probe(orders_a,orders_b):
 r=real(orders_a,orders_b)
 for i in r['issues']:
  if i['code']=='MISSING_ORDER' and i['order_id'] in ('K1','K2'):
   i['a']=i['b']=None
   changed.append(1)
 return r
with patch('test_orders.reconcile_orders',probe):
 r=unittest.TestResult()
 suite.run(r)
 print('modified',len(changed),'methods',r.testsRun,'failed',len(r.failures),'errors',len(r.errors),'skips',len(r.skipped))
 print([case.id() for case,_ in r.failures])
"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import unittest
from unittest.mock import patch
import src.reconciliation as api
real=api.reconcile_orders
import sys
suite=unittest.defaultTestLoader.discover('tests')
changed=[]
def probe(orders_a,orders_b):
 r=real(orders_a,orders_b)
 if (isinstance(orders_b,list) and len(orders_b)==1 and type(orders_b[0]) is dict and type(orders_b[0].get('amount')) is int and orders_b[0]['amount']==0 and type(orders_b[0].get('order_id')) is str and orders_b[0]['order_id']=='K1' and isinstance(orders_a,list)
     and len(orders_a)==1 and r['status']=='ISSUES' and r['summary']['unidentified_records']==1):
  r['summary']['issue_orders']=0
  changed.append(1)
 return r
with patch('test_orders.reconcile_orders',probe):
 r=unittest.TestResult()
 suite.run(r)
 print('modified',len(changed),'methods',r.testsRun,'failed',len(r.failures),'errors',len(r.errors),'skips',len(r.skipped))
 print([case.id() for case,_ in r.failures])
"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import json,sys,copy
from unittest.mock import patch
import src.reconciliation as m
r=m.reconcile_orders
def row(k='K1',n=0,t='已付款'): return dict(order_id=k,amount=n,status=t)
n=0
for f,vs in [('order_id',[' K1','K1 ','',1,None]),('amount',[-1,1.0,'1',True,False,None]),('status',['已支付','已付款 ',None])]:
 for v in vs:
  a=row();a[f]=v
  b=r([a],[row()]); s=b['summary']
  assert b['status']=='ISSUES' and b['complete'] is False and s['issue_orders']==1
  if f=='order_id':
   assert s['unidentified_records']==1 and s['included_orders']==1 and [i['code'] for i in b['issues']]==['MISSING_ORDER','INVALID_ID'] and b['issues'][0]['source']=='A'
  else:
   assert s['unidentified_records']==0 and s['included_orders']==0 and b['scope']['isolated_ids']==['K1'] and [i['code'] for i in b['issues']]==['INVALID_'+f.upper()]
  u=f=='order_id'
  assert b['scope']==dict(input_a=1,input_b=1,excluded_a=1,excluded_b=int(not u),isolated_ids=[] if u else ['K1'])
  assert not any(s[k] for k in ('total_a','total_b','net_difference','absolute_difference'))
  assert sum(s['problem_counts'].values())==1+u
  if u: assert b['issues'][0]['b']==dict(index=0,amount=0,status='已付款')
  n+=1
print('T017 zero cases',n)
x=r([row('K1',30)],[row('K2',20)])
assert x['issues']==[dict(code='MISSING_ORDER',source='B',indices=[],order_id='K1',field=None,a=dict(index=0,amount=30,status='已付款'),b=None),dict(code='MISSING_ORDER',source='A',indices=[],order_id='K2',field=None,a=None,b=dict(index=0,amount=20,status='已付款'))]
print('T004 public evidence OK')
for name in ['_precheck','_scan_source','_isolate','_match_orders','_summarize','_issue_sort_key']:
 with patch.object(m,name,side_effect=RuntimeError('demo_private')):
  z=r([row()],[])
  assert z==dict(status='ERROR',schema_version='1.0',summary=None,scope=None,issues=[],complete=False,error=dict(code='EXECUTION_FAILED',reason='本地对账执行失败'))
print('six injected faults clean')
print('long ID',r([row('x'*100000)],[row('x'*100000)])['status'])
"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "from tests import benchmark_orders as b
from src.reconciliation import reconcile_orders
n=0
for c in 'ABC':
 r=reconcile_orders(*b.make_inputs(c))
 b.verify(c,r)
 def reject(x):
  global n
  try: b.verify(c,x)
  except AssertionError: n+=1; return
  raise AssertionError('accepted')
 for k in r: reject({i:v for i,v in r.items() if i!=k})
 reject(dict(r,unknown=1))
 reject(dict(r,summary=dict(r['summary'],unidentified_records=False)))
 reject(dict(r,scope=dict(r['scope'],isolated_ids=())))
 reject(dict(r,summary=dict(r['summary'],extra=None)))
 reject(dict(r,summary=dict(r['summary'],problem_counts={})))
 if c=='A': reject(dict(r,summary=dict(r['summary'],net_difference=False)))
 else:
  x=r['issues'].copy()
  x[0],x[1]=x[1],x[0]
  reject(dict(r,issues=x))
  x=r['issues'].copy()
  x[0]=dict(x[0],indices=())
  reject(dict(r,issues=x))
print(n,'rejected')
"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import unittest,collections
class Count(unittest.TestResult):
 def addSubTest(self,test,sub,err):
  super().addSubTest(test,sub,err)
  if err is None: counts[type(test).__name__]+=1
counts=collections.Counter()
r=Count()
unittest.defaultTestLoader.discover('tests').run(r)
print(r,counts,sum(counts.values()),len(r.skipped))
assert r.wasSuccessful() and not r.skipped"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import random,copy,collections,json
from src.reconciliation import reconcile_orders
rnd=random.Random(20261223)
paid='已付款'
pending='待付款'
keys=('order_id','amount','status')
def sample():
 r=dict(order_id=rnd.choice(['a','A','01','1','z','a b','x','x','y','a ','',None]),amount=rnd.choice([0,1,4,10,500,10**30,-1,True,1.0]),status=rnd.choice([paid,pending,paid,pending,None]))
 if rnd.randrange(8)==0: del r[rnd.choice(keys)]
 return None if rnd.randrange(15)==0 else r
for trial in range(1500):
 sides=[[sample() for _ in range(rnd.randrange(10))] for j in range(2)]
 before=copy.deepcopy(sides)
 ids=set()
 excluded=set()
 unknown=set()
 affected=set()
 codes=collections.Counter()
 for s,rows in enumerate(sides):
  for i,r in enumerate(rows):
   if r is None:
    unknown.add((s,i)); codes['NOT_DICT']+=1; continue
   k,v,t=map(r.get,keys)
   checks=[type(k)==str and bool(k.strip()) and k==k.strip(),type(v)==int and v>=0,t in [paid,pending]]
   for key,ok,reason in zip(keys,checks,['INVALID_ID','INVALID_AMOUNT','INVALID_STATUS']):
    if not ok: codes[reason if key in r else 'MISSING_FIELD']+=1
   if not checks[0]: unknown.add((s,i)); continue
   ids.add(k)
   if not all(checks): affected.add(k)
 grouped={k:[[r for r in rows if r and r.get('order_id')==k] for rows in sides] for k in ids}
 for k,pair in grouped.items():
  for items in pair:
   if len(items)>1: codes['DUPLICATE_ID']+=1; affected.add(k)
 h=affected.copy()
 totals=[0,0]; absolute=0
 for k in ids-h:
  a,b=grouped[k]
  x=a[0]['amount'] if a else 0
  y=b[0]['amount'] if b else 0
  totals[0]+=x; totals[1]+=y; absolute+=abs(x-y)
  if not a or not b: codes['MISSING_ORDER']+=1; affected.add(k)
  else:
   if x!=y: codes['AMOUNT_MISMATCH']+=1; affected.add(k)
   if a[0]['status']!=b[0]['status']: codes['STATUS_MISMATCH']+=1; affected.add(k)
 exc=[sum(1 for i,r in enumerate(rows) if (s,i) in unknown or r['order_id'] in h) for s,rows in enumerate(sides)]
 res=reconcile_orders(*sides); m=res['summary']
 assert sides==before and res==json.loads(json.dumps(res))
 assert res['status']==('ISSUES' if codes else 'PASS') and res['complete']==(sum(exc)==0)
 assert [m['total_a'],m['total_b']]==totals and m['net_difference']==totals[0]-totals[1] and m['absolute_difference']==absolute
 assert m['included_orders']==len(ids-h) and m['issue_orders']==len(affected) and m['unidentified_records']==len(unknown)
 assert collections.Counter(m['problem_counts'])==codes==collections.Counter(item['code'] for item in res['issues'])
 assert res['scope']==dict(input_a=len(sides[0]),input_b=len(sides[1]),excluded_a=exc[0],excluded_b=exc[1],isolated_ids=sorted(h))
print('1500 independent comparisons OK')"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import ast,pathlib,sys
for name in ['src/reconciliation.py','tests/test_reconciliation.py','tests/test_orders.py','tests/benchmark_orders.py']:
 tree=ast.parse(pathlib.Path(name).read_text(encoding='utf8'))
 imports={x.name.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.Import) for x in n.names}
 imports.update(n.module.split('.')[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom))
 print(name,sorted(imports))
 assert imports <= sys.stdlib_module_names|{'src','tests'}"
~~~

~~~powershell
.\.venv\Scripts\python.exe -B -S -c "import os, subprocess, sys
guard = '''import sys
blocked=[]
def guard(event,args):
    if event in ('socket.connect','socket.getaddrinfo','socket.gethostbyname','socket.gethostbyaddr','socket.getnameinfo','socket.sendto','socket.sendmsg','sqlite3.connect','http.client.connect','urllib.Request'):
        blocked.append(event)
        raise RuntimeError('offline guard')
sys.addaudithook(guard)
'''
runner = '''import unittest, subprocess, sys, json, hashlib, copy
real = subprocess.run
seeds=[]
def guarded(cmd, **kw):
    assert cmd[:3]==[sys.executable,'-B','-c']
    seeds.append(kw['env']['PYTHONHASHSEED'])
    return real([sys.executable,'-S','-B','-c',hook+cmd[3]+chr(10)+'assert not blocked'], **kw)
subprocess.run=guarded
suite=unittest.defaultTestLoader.discover('tests')
r=unittest.TextTestRunner(verbosity=0).run(suite)
assert r.testsRun==69 and r.wasSuccessful() and not r.skipped and seeds==['17','953']
from tests import benchmark_orders as bench
from src.reconciliation import reconcile_orders
a,b=bench.make_inputs('C')
before=copy.deepcopy((a,b))
res=reconcile_orders(a,b)
bench.verify('C',res)
assert before==(a,b) and not blocked
print('network/db attempts',len(blocked),'nested seeds',seeds,'input unchanged')
print(hashlib.sha256(json.dumps(res,sort_keys=True).encode()).hexdigest())
'''
digests=[]
for seed in ('13','71'):
    env={'SystemRoot':os.environ['SystemRoot'],'PYTHONHASHSEED':seed}
    child=subprocess.run([sys.executable,'-B','-S','-c',guard+'hook='+repr(guard)+chr(10)+runner],env=env,capture_output=True,text=True)
    print(seed,child.returncode,child.stdout,child.stderr)
    child.check_returncode()
    digests.append(child.stdout.strip().splitlines()[-1])
assert len(set(digests))==1"
~~~
