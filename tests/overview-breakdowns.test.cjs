const {test}=require('node:test');const assert=require('node:assert/strict');
const {overviewBills,personalTotals,loanSummaries}=require('../static/record-filters.js');
const bills=[
 {id:1,title:'First',loan_id:1,responsible_id:1,responsible:'A',balance:'10.01',amount:'10.01',due_date:'2026-12-05',status:'upcoming',visibility:'family',payments:[]},
 {id:2,title:'Second',loan_id:1,responsible_id:2,responsible:'B',balance:'20.02',amount:'20.02',due_date:'2026-12-12',status:'upcoming',visibility:'family',payments:[]},
 {id:3,title:'Old paid',loan_id:1,responsible_id:3,responsible:'Former',balance:'0',amount:'30',due_date:'2026-11-01',status:'paid',payments:[]},
 {id:4,title:'Private',responsible_id:1,balance:'5',due_date:'2026-12-04',visibility:'private',status:'overdue'},
 {id:5,title:'Emergency only',responsible_id:1,balance:'999',due_date:'2026-12-05',ordinary_visible:false},
 {id:6,title:'Next month',responsible_id:1,balance:'7',due_date:'2027-01-01',visibility:'family'}
];
test('summary scopes reconcile in cents and include every contributing installment',()=>{
 const sum=scope=>overviewBills(bills,1,'2026-12-05',scope).reduce((n,b)=>n+Math.round(Number(b.balance)*100),0)/100;
 const totals=personalTotals(bills,1,'2026-12-05');
 assert.equal(sum('personal'),totals.personal);assert.equal(sum('month'),totals.month);assert.equal(sum('family'),totals.family);
 assert.deepEqual(overviewBills(bills,1,'2026-12-05','week').map(b=>b.id),[1,2]);
 assert.deepEqual(overviewBills(bills,1,'2026-12-05','overdue').map(b=>b.id),[4]);
 assert.equal(sum('week'),30.03);assert.equal(overviewBills(bills,1,'2026-12-05','unknown').length,0);
});
test('loan current payer labels exclude settled history without concealing other unpaid assignments',()=>{
 const loan={id:1,total:'60.03',installments:3};
 assert.equal(loanSummaries([loan],bills)[0].responsible,'A, B');
 const reassigned=bills.map(b=>b.id===1?{...b,responsible:'B',responsible_id:2}:b);
 assert.equal(loanSummaries([loan],reassigned)[0].responsible,'B');
 assert.equal(bills[2].responsible,'Former');
});
test('month and seven-day windows cross calendar boundaries deterministically',()=>{
 assert.deepEqual(overviewBills(bills,1,'2026-12-31','week').map(b=>b.id),[6]);
 assert.deepEqual(overviewBills(bills,1,'2027-01-01','month').map(b=>b.id),[6]);
});
