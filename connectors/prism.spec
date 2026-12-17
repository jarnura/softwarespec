# Prism, as one more overlay on the universe. This is a thin slice: only the nodes on
# the route create_access_token > create_order > authorize. Every other node is left
# out, and a node that is left out counts as unknown.
#
# Evidence is the copy of Prism's contract in sources/prism, generated from
# juspay/hyperswitch-prism at commit e95bc1a. The tool opens each file and looks for
# every name written after '::'.

connector prism
  @universe 3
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

outside scheduled_capture
  @note A fourth capture method.
  @evidence sources/prism/choices.yaml :: enum.CaptureMethod, SCHEDULED

outside sequential_automatic_capture
  @note A fifth capture method.
  @evidence sources/prism/choices.yaml :: enum.CaptureMethod, SEQUENTIAL_AUTOMATIC

outside partially_authorized
  @note A payment status the universe has no state for.
  @evidence sources/prism/choices.yaml :: enum.PaymentStatus, PARTIALLY_AUTHORIZED

# From proposal authorize_arguments, approved 2026-12-17.
setup_future_usage is future_usage_off_session: supported
  @their_name setup_future_usage = OFF_SESSION
  @evidence sources/prism/choices.yaml :: enum.FutureUsage, OFF_SESSION
  @evidence sources/prism/records.yaml :: setup_future_usage?: FutureUsage

setup_future_usage is future_usage_on_session: supported
  @their_name setup_future_usage = ON_SESSION
  @evidence sources/prism/choices.yaml :: enum.FutureUsage, ON_SESSION
  @evidence sources/prism/records.yaml :: setup_future_usage?: FutureUsage

payment_experience is redirect_to_url: supported
  @their_name payment_experience = REDIRECT_TO_URL
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, REDIRECT_TO_URL
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_experience is invoke_sdk_client: supported
  @their_name payment_experience = INVOKE_SDK_CLIENT
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, INVOKE_SDK_CLIENT
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_experience is display_qr_code: supported
  @their_name payment_experience = DISPLAY_QR_CODE
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, DISPLAY_QR_CODE
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_experience is one_click: supported
  @their_name payment_experience = ONE_CLICK
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, ONE_CLICK
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_experience is link_wallet: supported
  @their_name payment_experience = LINK_WALLET
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, LINK_WALLET
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_experience is invoke_payment_app: supported
  @their_name payment_experience = INVOKE_PAYMENT_APP
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, INVOKE_PAYMENT_APP
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_experience is display_wait_screen: supported
  @their_name payment_experience = DISPLAY_WAIT_SCREEN
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, DISPLAY_WAIT_SCREEN
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_experience is collect_otp: supported
  @their_name payment_experience = COLLECT_OTP
  @evidence sources/prism/choices.yaml :: enum.PaymentExperience, COLLECT_OTP
  @evidence sources/prism/records.yaml :: payment_experience?: PaymentExperience

payment_channel is ecommerce: supported
  @their_name payment_channel = ECOMMERCE
  @evidence sources/prism/choices.yaml :: enum.PaymentChannel, ECOMMERCE
  @evidence sources/prism/records.yaml :: payment_channel?: PaymentChannel

payment_channel is mail_order: supported
  @their_name payment_channel = MAIL_ORDER
  @evidence sources/prism/choices.yaml :: enum.PaymentChannel, MAIL_ORDER
  @evidence sources/prism/records.yaml :: payment_channel?: PaymentChannel

payment_channel is telephone_order: supported
  @their_name payment_channel = TELEPHONE_ORDER
  @evidence sources/prism/choices.yaml :: enum.PaymentChannel, TELEPHONE_ORDER
  @evidence sources/prism/records.yaml :: payment_channel?: PaymentChannel

tokenization_strategy is tokenize_at_psp: supported
  @their_name tokenization_strategy = TOKENIZATION_TOKENIZE_AT_PSP
  @evidence sources/prism/choices.yaml :: enum.Tokenization, TOKENIZATION_TOKENIZE_AT_PSP
  @evidence sources/prism/records.yaml :: tokenization_strategy?: Tokenization

tokenization_strategy is skip_psp: supported
  @their_name tokenization_strategy = TOKENIZATION_SKIP_PSP
  @evidence sources/prism/choices.yaml :: enum.Tokenization, TOKENIZATION_SKIP_PSP
  @evidence sources/prism/records.yaml :: tokenization_strategy?: Tokenization

threeds_completion_indicator is three_ds_completion_indicator_success: supported
  @their_name threeds_completion_indicator = THREE_DS_COMPLETION_INDICATOR_SUCCESS
  @evidence sources/prism/choices.yaml :: enum.ThreeDsCompletionIndicator, THREE_DS_COMPLETION_INDICATOR_SUCCESS
  @evidence sources/prism/records.yaml :: threeds_completion_indicator?: ThreeDsCompletionIndicator

threeds_completion_indicator is three_ds_completion_indicator_failure: supported
  @their_name threeds_completion_indicator = THREE_DS_COMPLETION_INDICATOR_FAILURE
  @evidence sources/prism/choices.yaml :: enum.ThreeDsCompletionIndicator, THREE_DS_COMPLETION_INDICATOR_FAILURE
  @evidence sources/prism/records.yaml :: threeds_completion_indicator?: ThreeDsCompletionIndicator

threeds_completion_indicator is three_ds_completion_indicator_not_available: supported
  @their_name threeds_completion_indicator = THREE_DS_COMPLETION_INDICATOR_NOT_AVAILABLE
  @evidence sources/prism/choices.yaml :: enum.ThreeDsCompletionIndicator, THREE_DS_COMPLETION_INDICATOR_NOT_AVAILABLE
  @evidence sources/prism/records.yaml :: threeds_completion_indicator?: ThreeDsCompletionIndicator

mit_category is installment_mit: supported
  @their_name mit_category = INSTALLMENT_MIT
  @evidence sources/prism/choices.yaml :: enum.MitCategory, INSTALLMENT_MIT
  @evidence sources/prism/records.yaml :: mit_category?: MitCategory

mit_category is unscheduled_mit: supported
  @their_name mit_category = UNSCHEDULED_MIT
  @evidence sources/prism/choices.yaml :: enum.MitCategory, UNSCHEDULED_MIT
  @evidence sources/prism/records.yaml :: mit_category?: MitCategory

mit_category is recurring_mit: supported
  @their_name mit_category = RECURRING_MIT
  @evidence sources/prism/choices.yaml :: enum.MitCategory, RECURRING_MIT
  @evidence sources/prism/records.yaml :: mit_category?: MitCategory

mit_category is resubmission_mit: supported
  @their_name mit_category = RESUBMISSION_MIT
  @evidence sources/prism/choices.yaml :: enum.MitCategory, RESUBMISSION_MIT
  @evidence sources/prism/records.yaml :: mit_category?: MitCategory

mit_category is subscription_mit: supported
  @their_name mit_category = SUBSCRIPTION_MIT
  @evidence sources/prism/choices.yaml :: enum.MitCategory, SUBSCRIPTION_MIT
  @evidence sources/prism/records.yaml :: mit_category?: MitCategory
