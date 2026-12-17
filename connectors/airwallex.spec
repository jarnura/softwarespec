# Airwallex, filled in a fresh run on 17 December 2026 from five pages of its public
# API reference, fetched during the run. A verdict here rests only on what those pages
# said. Where a page did not say, the verdict is unknown.

connector airwallex
  @universe 2
  @note Card payments through the Payment Intents API.

# Units
create_order: supported
  @their_name create a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/create.md :: POST /api/v1/pa/payment_intents/create, amount, currency, merchant_order_id, request_id

authorize: supported
  @their_name confirm a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: POST /api/v1/pa/payment_intents/{id}/confirm, request_id, payment_method

capture: supported
  @their_name capture a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/capture.md :: POST /api/v1/pa/payment_intents/{id}/capture, amount

get_status: supported
  @their_name retrieve a payment intent
  @note The part of the page that was read gives the path. It does not list the status values; the confirm page does.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/retrieve :: GET /api/v1/pa/payment_intents/{id}

# Options
capture_method is automatic: supported
  @their_name payment_method_options.card.auto_capture = true, the default
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: payment_method_options.card.auto_capture

capture_method is manual: supported
  @their_name payment_method_options.card.auto_capture = false
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: payment_method_options.card.auto_capture

capture_method is manual_multiple: unknown
  @note The capture page does not say whether capture can be called more than once on one payment intent.

authentication_type is three_ds: supported
  @their_name payment_method_options.card.three_ds_action = FORCE_3DS
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: three_ds_action, FORCE_3DS, REQUIRES_CUSTOMER_ACTION

authentication_type is no_three_ds: supported
  @their_name payment_method_options.card.three_ds_action = SKIP_3DS
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: three_ds_action, SKIP_3DS

order is with_order: supported
  @note Confirm is called on a payment intent that already exists.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: POST /api/v1/pa/payment_intents/{id}/confirm

order is without_order: unsupported
  @note The confirm path takes the id of a payment intent, so a payment cannot start without one.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: POST /api/v1/pa/payment_intents/{id}/confirm

# Conditions
capture_amount = authorized_amount: supported
  @note The capture call takes an optional amount to capture.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/capture.md :: amount, captured_amount

capture_amount < authorized_amount: unknown
  @note The page speaks of funds captured partially, but the amount field does not say it may be less than the authorized amount.

# Values the processor returns
gives order_id: supported
  @their_name id
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/create.md :: id

gives connector_transaction_id: supported
  @their_name id of the payment intent; latest_payment_attempt.id for the attempt
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: id, latest_payment_attempt.id

gives net_charged_amount: supported
  @their_name captured_amount
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/capture.md :: captured_amount

gives authorized_amount: unknown
  @note The confirm response has amount and latest_payment_attempt.amount. No field is described as the authorized amount.

gives network_code: unknown
  @note The universe does not say which code this is. Candidates on the confirm page: latest_payment_attempt.authorization_code, provider_original_response_code, payment_method_transaction_id.

# Things Airwallex has that the universe has no node for.

outside authorization_type
  @note A card payment is final_auth or pre_auth. pre_auth requires auto_capture to be false.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: payment_method_options.card.authorization_type, final_auth, pre_auth

outside external_three_ds
  @note 3DS done by the merchant's own provider, with the result passed in on confirm.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: EXTERNAL_3DS, payment_method.card.external_three_ds

outside three_ds_exemption
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: three_ds_exemption, TRA, LVP, ANONYMOUS

outside next_action
  @note What the customer must do next: a redirect, a QR code, an SDK call or a PIN.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: next_action, redirect, redirect_iframe, render_qrcode, call_sdk, request_pin

outside review_hold
  @note A payment intent status the universe has no state for.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: PENDING_REVIEW

outside cancelled
  @note A payment intent status the universe has no state for.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: CANCELLED

outside idempotency_key
  @note Create and confirm both require a request_id.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/create.md :: request_id

# From proposal access_token, approved 2026-12-17.
create_access_token: supported
  @their_name login
  @evidence https://www.airwallex.com/docs/api/authentication/api_access_token/login :: POST /api/v1/authentication/login, x-api-key, x-client-id

access is with_token: supported
  @their_name Authorization: Bearer
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/create.md :: Authorization, POST /api/v1/authentication/login

access is without_token: unsupported
  @note The Authorization header is marked required.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/create.md :: Authorization

gives access_token: supported
  @their_name token
  @evidence https://www.airwallex.com/docs/api/authentication/api_access_token/login :: token, expires_at
