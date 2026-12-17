# Prism, as one more overlay on the universe. This is a thin slice: only the nodes on
# the route create_access_token > create_order > authorize. Every other node is left
# out, and a node that is left out counts as unknown.
#
# Evidence is the copy of Prism's contract in sources/prism, generated from
# juspay/hyperswitch-prism at commit e95bc1a. The tool opens each file and looks for
# every name written after '::'.

connector prism
  @note Hyperswitch Prism's contract (its proto services and messages), not a processor.

# Units
create_access_token: supported
  @their_name MerchantAuthenticationService.CreateServerAuthenticationToken
  @evidence sources/prism/operations.yaml :: MerchantAuthenticationService.CreateServerAuthenticationToken, Generate short-lived connector authentication token.

create_order: supported
  @their_name PaymentService.CreateOrder
  @evidence sources/prism/operations.yaml :: PaymentService.CreateOrder, PaymentServiceCreateOrderRequest

authorize: supported
  @their_name PaymentService.Authorize
  @evidence sources/prism/operations.yaml :: PaymentService.Authorize, PaymentServiceAuthorizeRequest

# Options
capture_method is automatic: supported
  @their_name capture_method = AUTOMATIC
  @evidence sources/prism/choices.yaml :: enum.CaptureMethod, AUTOMATIC
  @evidence sources/prism/records.yaml :: capture_method?: CaptureMethod

capture_method is manual: supported
  @their_name capture_method = MANUAL
  @evidence sources/prism/choices.yaml :: enum.CaptureMethod, MANUAL

capture_method is manual_multiple: supported
  @their_name capture_method = MANUAL_MULTIPLE
  @evidence sources/prism/choices.yaml :: enum.CaptureMethod, MANUAL_MULTIPLE

authentication_type is three_ds: supported
  @their_name auth_type = THREE_DS
  @evidence sources/prism/choices.yaml :: enum.AuthenticationType, THREE_DS
  @evidence sources/prism/records.yaml :: auth_type: AuthenticationType

authentication_type is no_three_ds: supported
  @their_name auth_type = NO_THREE_DS
  @evidence sources/prism/choices.yaml :: enum.AuthenticationType, NO_THREE_DS

order is with_order: supported
  @their_name connector_order_id on the authorize request
  @evidence sources/prism/records.yaml :: connector_order_id?: string

order is without_order: supported
  @note connector_order_id is optional on the authorize request.
  @evidence sources/prism/records.yaml :: connector_order_id?: string

access is with_token: supported
  @their_name state.access_token
  @evidence sources/prism/records.yaml :: state?: ConnectorState, access_token?: AccessToken

access is without_token: supported
  @note state, and access_token inside it, are both optional.
  @evidence sources/prism/records.yaml :: state?: ConnectorState, access_token?: AccessToken

# Values Prism's responses carry
gives access_token: supported
  @their_name access_token
  @evidence sources/prism/records.yaml :: MerchantAuthenticationServiceCreateServerAuthenticationTokenResponse, access_token: SecretString

gives order_id: supported
  @their_name connector_order_id
  @evidence sources/prism/records.yaml :: PaymentServiceCreateOrderResponse, connector_order_id?: string

gives connector_transaction_id: supported
  @their_name connector_transaction_id
  @evidence sources/prism/records.yaml :: PaymentServiceAuthorizeResponse, connector_transaction_id?: string

gives authorized_amount: supported
  @their_name authorized_amount
  @note Seen on the authorize response. The get response is outside this slice.
  @evidence sources/prism/records.yaml :: PaymentServiceAuthorizeResponse, authorized_amount?: int64

gives network_code: unknown
  @note The universe does not say which code this is. Candidates on the authorize response: network_transaction_id, network_txn_link_id.

# Things these three calls have in Prism that the universe has no node for.
# Not a full list: the authorize request alone has 64 fields.

outside address
  @note Authorize always requires an address. The universe's authorize does not need one.
  @evidence sources/prism/records.yaml :: address: PaymentAddress

outside scheduled_capture
  @note A fourth capture method.
  @evidence sources/prism/choices.yaml :: enum.CaptureMethod, SCHEDULED

outside sequential_automatic_capture
  @note A fifth capture method.
  @evidence sources/prism/choices.yaml :: enum.CaptureMethod, SEQUENTIAL_AUTOMATIC

outside partially_authorized
  @note A payment status the universe has no state for.
  @evidence sources/prism/choices.yaml :: enum.PaymentStatus, PARTIALLY_AUTHORIZED

outside merchant_request_id
  @note An optional id the caller can send on each call. The contract does not say what it is used for.
  @evidence sources/prism/records.yaml :: merchant_request_id?: string
