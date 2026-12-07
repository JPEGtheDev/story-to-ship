Feature: Pricing

  Scenario: Bulk order gets 10 percent off
    Given a quantity of 10 at unit price 10
    When price_for runs
    Then the price is 90
    And last_price is written to the store
