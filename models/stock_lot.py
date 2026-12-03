from odoo import models


class StockLot(models.Model):
    _inherit = 'stock.lot'

    def _product_qty(self):
        """Work around a core Odoo bug: this method's quant search domain
        (in stock/models/stock_lot.py) has no explicit company_id term at
        all - it relies entirely on the implicit multi-company record rule,
        which filters by self.env.companies (the full allowed-companies
        list), not self.env.company (the single one .with_company() sets).

        For a lot shared across companies (e.g. by design for inter-company
        transfers), this means a session with multiple companies allowed
        sums every company's on-hand quantity for the lot instead of just
        the current one's share - trivially triggered by Odoo's own
        Branches feature auto-selecting sibling companies in the switcher.

        Fix: force self.env.companies down to the single current company
        before calling the original logic, so the record rule narrows
        correctly. This also corrects stock.lot.total_value downstream,
        since that field uses this same product_qty as an input.
        """
        if len(self.env.companies) <= 1:
            return super()._product_qty()

        narrowed = self.with_context(allowed_company_ids=[self.env.company.id])
        super(StockLot, narrowed)._product_qty()
        narrowed_by_id = {lot.id: lot for lot in narrowed}
        for lot in self:
            lot.product_qty = narrowed_by_id[lot.id].product_qty
