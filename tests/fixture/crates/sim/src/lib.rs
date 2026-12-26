//! The fixture's simulation: a wallet and a state hash.

/// Cash after a purchase, or `None` when it is refused.
pub fn buy(cash: i64, price: i64) -> Option<i64> {
    if price >= 0 && price <= cash {
        Some(cash - price)
    } else {
        None
    }
}

/// One step of the state: FNV-1a over the inputs seen so far.
pub fn step(state: u64, input: u64) -> u64 {
    (state ^ input).wrapping_mul(0x100_0000_01b3)
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn a_purchase_takes_the_price() {
        assert_eq!(buy(10, 4), Some(6));
        assert_eq!(buy(3, 4), None);
    }

    #[test]
    #[ignore]
    fn a_slow_soak() {}
}
