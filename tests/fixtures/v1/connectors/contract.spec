# A small second overlay for the tests, with evidence in a file instead of a web page.
connector contract
authorize: supported
  @their_name PaymentService.Authorize
  @evidence contract/messages.txt :: PaymentService.Authorize
create_order: supported
  @their_name PaymentService.CreateOrder
  @evidence contract/messages.txt :: PaymentService.CreateOrder
capture_method is automatic: supported
  @their_name capture_method = AUTOMATIC
  @evidence contract/messages.txt :: capture_method?: CaptureMethod
authentication_type is no_three_ds: supported
  @evidence contract/messages.txt :: AuthorizeRequest
order is with_order: supported
  @their_name connector_order_id
  @evidence contract/messages.txt :: connector_order_id
order is without_order: supported
  @evidence contract/messages.txt :: connector_order_id
gives order_id: supported
  @their_name connector_order_id
  @evidence contract/messages.txt :: connector_order_id
outside address
  @note Authorize requires an address.
  @evidence contract/messages.txt :: AuthorizeRequest
