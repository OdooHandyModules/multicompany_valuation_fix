from odoo import models


class StockMove(models.Model):
    _inherit = 'stock.move'

    def _set_value(self, recompute_date=None, skip_check=False):
        """Value each move in its own company, then carry value changes across companies.

        1. Core `_set_value` sizes FIFO stacks with quantities over every selected company
           (`_with_valuation_context` uses env.companies) and recomputes standard prices and
           replays FIFO for `self.env.company`
           (product._update_standard_price, _correct_inventory_valuation, _get_stock_moves_with_
           valuation_by_product all use env.company). Validating a branch document while the parent
           is the active company therefore refreshed the parent's cost, leaving the branch's cost
           stale or at 0, replays searched the wrong company's moves, and a bond shipment was costed
           as if Kigali's bottles were in the bond (value silently lost). Each company's moves are
           now valued with only that company selected.
        2. When a move is re-valued after part of its goods already left for another company (a
           bill, a PO price change or a landed cost arriving after an inter-company transfer), core
           re-costs the sending company's outgoing move but never the receiving company's chained
           incoming move, whose value was a snapshot of the old cost: value disappeared (or
           appeared) between the companies. The chained incoming moves of every outgoing move whose
           value changed are now re-valued too, through core's own previous-company valuation.
        """
        if not self:
            return super()._set_value(recompute_date=recompute_date, skip_check=skip_check)
        changed = self.env['stock.move']
        for company, moves in self.grouped('company_id').items():
            # only this company selected: core sizes the FIFO stack with quantities over
            # env.companies, so another selected company's stock was counted as this one's
            narrowed = moves.with_context(allowed_company_ids=[company.id])
            res = super(StockMove, narrowed)._set_value(recompute_date=recompute_date, skip_check=skip_check)
            changed |= res.with_env(self.env) if res else self.env['stock.move']
        if not skip_check:
            (changed | self)._mcvf_revalue_other_company_receipts()
        return changed

    def _mcvf_shipment(self):
        """All moves of the inter-company shipment(s) `self` belongs to: the sending moves into the
        transit and the receiving moves out of it, following move_orig_ids / move_dest_ids through
        every split (partial shipments and receipts, backorders). Returns (outs, ins)."""
        transit = self.env.ref('stock.stock_location_inter_company', raise_if_not_found=False)
        outs, ins = self.sudo().browse(), self.sudo().browse()
        if not transit:
            return outs, ins
        todo = self.sudo()
        while todo:
            outs_new = todo.filtered(lambda m: m.location_dest_id == transit) - outs
            ins_new = todo.filtered(lambda m: m.location_id == transit) - ins
            outs |= outs_new
            ins |= ins_new
            todo = ((outs_new.move_dest_ids | ins_new.move_orig_ids).filtered(
                lambda m: m.location_id == transit or m.location_dest_id == transit) - outs - ins)
        return outs, ins

    def _mcvf_revalue_other_company_receipts(self):
        # sudo: valuation runs with a single company selected, where the multi-company record rules
        # would hide the other company's chained moves (as core's own valuation code reads in sudo)
        self = self.sudo()  # noqa: PLW0642
        depth = self.env.context.get('mcvf_depth', 0)
        if depth >= 4:
            return
        transit = self.env.ref('stock.stock_location_inter_company', raise_if_not_found=False)
        outs = self.filtered(lambda m: m.state == 'done' and m.is_out and m.location_dest_id == transit)
        if not outs:
            return
        dests = self.browse()
        for out in outs:
            dests |= out._mcvf_shipment()[1]
        dests = dests.filtered(lambda d: d.state == 'done' and d.is_in)
        if not dests:
            return
        before = {d.id: d.value for d in dests}
        dests = dests.with_context(mcvf_depth=depth + 1)
        for company, moves in dests.grouped('company_id').items():
            moves = moves.with_context(allowed_company_ids=[company.id])
            new_values = {m.id: m.sudo()._get_value() for m in moves}
            to_redo = moves.filtered(lambda m: not company.currency_id.is_zero(new_values[m.id] - before[m.id]))
            if to_redo:
                to_redo._set_value()

    def _get_value_from_previous_company(self, quantity):
        """Value a receipt from the inter-company transit from the whole shipment it belongs to.

        Core only handles a receipt chained to exactly one sending move; after any split (partial
        shipment, partly available pull request, backorders on either side) it falls back to the
        receiving company's own cost - often 0 - or prices a later part at the first part's cost.
        Here every receipt of a shipment gets value shipped x quantity / quantity shipped, so the
        value that arrives always equals the value that left, whatever the splits."""
        transit = self.env.ref('stock.stock_location_inter_company', raise_if_not_found=False)
        if not transit or self.location_id != transit or not self.move_orig_ids:
            return super()._get_value_from_previous_company(quantity)
        outs, _ins = self._mcvf_shipment()
        outs = outs.filtered(lambda m: m.state == 'done' and m.company_id != self.sudo().company_id)
        if not outs:
            return super()._get_value_from_previous_company(quantity)
        shipped_qty = sum(outs.mapped(lambda m: m.uom_id._compute_quantity(m.quantity, m.product_id.uom_id)))
        if self.product_id.uom_id.is_zero(shipped_qty):
            return super()._get_value_from_previous_company(quantity)
        return {
            'value': -1 * sum(outs.mapped('value')) * quantity / shipped_qty,
            'quantity': quantity,
            'description': self.env._('Value from shipment %(references)s',
                                      references=sorted(set(outs.mapped('reference')))),
        }
