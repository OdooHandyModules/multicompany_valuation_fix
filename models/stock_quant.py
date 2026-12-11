from odoo import models


class StockQuant(models.Model):
    _inherit = 'stock.quant'

    def _compute_value(self):
        """Value each quant in its own company when that company is selected.

        Core stock_account values a quant only if its location belongs to
        self.env.company (stock.location._should_be_valued()), so with several
        companies selected - e.g. a parent company with its branches, as Odoo's
        Branches feature does in the company switcher - every quant of a branch
        shows a value of 0 unless that branch is the *active* company. Stock by
        Location then reports a branch warehouse as worthless.

        Fix: compute each selected company's quants with that company active,
        so each is valued from its own books (product total_value, which this
        module also scopes to one company, so values are never summed across
        companies). Quants of companies that are not selected keep 0, as in core.
        """
        if len(self.env.companies) <= 1:
            return super()._compute_value()

        selected = set(self.env.companies.ids)
        groups = {}
        for quant in self:
            company = quant.company_id.id or self.env.company.id
            groups.setdefault(company if company in selected else self.env.company.id, []).append(quant.id)

        for company_id, quant_ids in groups.items():
            ctx = dict(self.env.context, allowed_company_ids=[company_id])
            narrowed = self.browse(quant_ids).with_context(ctx)
            super(StockQuant, narrowed)._compute_value()
            for quant in self.browse(quant_ids):
                quant.value = narrowed.browse(quant.id).value


class StockQuantApply(models.Model):
    _inherit = 'stock.quant'

    def _apply_inventory(self, date=None):
        """Apply the counted decreases before the counted increases.

        Core validates all count moves of one Apply together. When the same wine is counted down in
        one place/lot and up in another (a count used to move bottles, or a lot correction), the
        increase is valued at (value left after the decrease) / (quantity after the increase): the
        moved bottles lose value, down to quantity-with-zero-value. Applying decreases first lets
        the increases be valued at the real remaining cost."""
        down = self.filtered(lambda q: q.uom_id.compare(q.inventory_diff_quantity, 0) < 0)
        up = self - down
        if down and up and (down.product_id & up.product_id):
            super(StockQuantApply, down)._apply_inventory(date)
            return super(StockQuantApply, up)._apply_inventory(date)
        return super()._apply_inventory(date)
