{
    'name': 'Multi-Company Valuation Fix',
    'version': '20.0.1.1.0',
    'category': 'Inventory/Inventory',
    'summary': "Per-company stock values and quantities when several companies (branches) are selected",
    'description': """
Workarounds for Odoo core multi-company bugs in stock valuation, all triggered by normal use of
Odoo's Branches feature: selecting a parent company in the company switcher also selects its
branches, so self.env.companies holds several companies.

* product.product total_value / avg_cost (stock_account _compute_value) sum the valuation of
  every company in self.env.companies instead of self.env.company.
* product.product quantities (stock _get_domain_locations) count the warehouses of every
  selected company, even after with_company().
* stock.lot product_qty relies on the multi-company record rule, so a lot shared between
  companies sums every selected company's quantity.
* stock.quant value is computed only for quants of the active company: with a parent company
  active, every branch quant shows 0 in Stock by Location. Each selected company's quants are
  now valued from that company's own books.

Each fix narrows the context to one company and calls the original code, so core FIFO/AVCO
logic is never duplicated. Remove the module once the core fixes land.
    """,
    'author': 'Terrassa Holdings',
    'depends': ['stock_account'],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
