{
    'name': 'Multi-Company Valuation Fix',
    'version': '19.0.1.0.0',
    'category': 'Inventory/Inventory',
    'summary': "Fix product.product.total_value summing across all companies in a branch group",
    'description': """
Workaround for an Odoo core bug in stock_account.product.product._compute_value():
total_value/avg_cost sum a product's valuation across every company in
self.env.companies instead of scoping to self.env.company.

This is trivially triggered by normal use of Odoo's Branches feature: selecting a
parent/branch-root company in the company switcher auto-selects all its branches,
inflating self.env.companies, which this field then incorrectly sums over.

Reported upstream; this module is a local stopgap until the core fix lands.
See /opt/odoo-stack/odoo_bug_report.md for full details.
    """,
    'author': 'Terrassa Holdings',
    'depends': ['stock_account'],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
