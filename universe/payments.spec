# The payments universe, in the spec language.
# A line without @ is part of the graph. A line with @ only describes it.
# Nothing here names a processor.

version 2

arg capture_method: automatic | manual | manual_multiple
  @note How the money is taken once a payment is approved.

arg authentication_type: three_ds | no_three_ds

arg order: with_order | without_order
  @note Whether an order is created with the processor before the payment.
  with_order needs order_id


unit create_order
  @note Registers the order with the processor. It changes no state.
  from initiated
  needs amount
  gives order_id


unit authorize
  @note Asks the processor to approve a payment.
  from initiated
  needs amount, payment_method_details, capture_method, authentication_type, order
  gives connector_transaction_id

  when capture_method is automatic
   and authentication_type is no_three_ds
  then charged
  gives network_code

  when capture_method is manual | manual_multiple
   and authentication_type is no_three_ds
  then authorized
  gives network_code, authorized_amount

  when authentication_type is three_ds
  then authentication_pending

  maybe pending
  maybe failed


unit capture
  @note Takes money that authorize reserved.
  from authorized
  needs connector_transaction_id, capture_amount
  gives net_charged_amount

  when capture_amount = authorized_amount
  then charged

  when capture_amount < authorized_amount
  then partially_captured


unit get_status
  @note Asks the processor where a pending payment stands.
  from pending
  needs connector_transaction_id

  when capture_method is automatic
  then charged

  when capture_method is manual | manual_multiple
  then authorized
  gives authorized_amount

  maybe failed


feature network_feature needs network_code
  @note Works only when authorize returns a network code.


# Added by proposal access_token, approved 2026-12-17, from airwallex.
arg access: with_token | without_token
  @note Whether calls carry a short-lived token obtained from a login call first.
  with_token needs access_token

unit create_access_token
  @note Exchanges the merchant's credentials for a short-lived token. It changes no state.
  needs merchant_credentials
  gives access_token

unit create_order
  needs access

unit authorize
  needs access

unit capture
  needs access

unit get_status
  needs access
