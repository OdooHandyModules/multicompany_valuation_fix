from odoo import models

QTY_FIELDS = ['qty_available', 'virtual_available', 'incoming_qty', 'outgoing_qty', 'free_qty']


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _compute_quantities(self):
        """Work around a core Odoo bug: _get_domain_locations() (in
        stock/models/product.py) filters quants/moves by
        ('company_id', 'in', self.env.companies.ids) - the full
        allowed-companies list - instead of the single self.env.company
        that .with_company() sets. A session with multiple companies
        allowed (trivially triggered by Odoo's own Branches feature
        auto-selecting sibling companies in the switcher) therefore sums
        qty_available/virtual_available/incoming_qty/outgoing_qty/free_qty
        across every allowed company instead of just the current one.

        Fix: force self.env.companies down to the single current company
        before calling the original logic, same approach as the
        total_value and stock.lot.product_qty fixes in this module.
        """
        if len(self.env.companies) <= 1:
            return super()._compute_quantities()

        narrowed = self.with_context(allowed_company_ids=[self.env.company.id])
        super(ProductProduct, narrowed)._compute_quantities()
        narrowed_by_id = {p.id: p for p in narrowed}
        for product in self:
            np = narrowed_by_id[product.id]
            for fname in QTY_FIELDS:
                product[fname] = np[fname]

    def _compute_value(self):
        """Work around a core Odoo bug in stock_account's _compute_value():
        total_value/avg_cost sum a product's valuation across every company
        in self.env.companies instead of scoping to self.env.company.

        This is trivially triggered by ordinary use of Odoo's Branches
        feature: selecting a parent/branch-root company in the company
        switcher auto-selects all its branches (see
        web/static/src/webclient/switch_company_menu/switch_company_menu.js,
        CompanySelector._selectCompany), inflating self.env.companies, which
        the core field then incorrectly sums over even when a caller has
        explicitly narrowed to one company via with_company().

        Fix: force self.env.companies down to the single current company
        before calling the original logic, so the existing summation
        degenerates to a sum over one element. This intentionally avoids
        duplicating stock_account's FIFO/AVCO computation logic so it keeps
        tracking any upstream changes to that logic automatically.
        """
        if len(self.env.companies) <= 1:
            return super()._compute_value()

        narrowed = self.with_context(allowed_company_ids=[self.env.company.id])
        super(ProductProduct, narrowed)._compute_value()
        narrowed_by_id = {p.id: p for p in narrowed}
        for product in self:
            np = narrowed_by_id[product.id]
            product.total_value = np.total_value
            product.avg_cost = np.avg_cost
            product.company_currency_id = np.company_currency_id
