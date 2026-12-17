# The first Airwallex file, written by hand on 17 December 2026 before the fresh run.
# Kept for comparison: python3 -m specc diff airwallex airwallex_old
# What Airwallex does about each node of the universe.
# A line without @ is a verdict on a universe node: supported, unsupported or unknown.
# Anything not listed is unknown. A line with @ describes the verdict above it.
# Filled from Airwallex's public documentation. Evidence is a page, then the exact
# names found on it.

connector airwallex
  @universe 1
  @note Card payments through the Payment Intents API.

create_order: supported
  @their_name create a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/create.md :: /api/v1/pa/payment_intents/create, amount, currency, merchant_order_id

authorize: supported
  @their_name confirm a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: /api/v1/pa/payment_intents/{id}/confirm, payment_method, auto_capture

capture: supported
  @their_name capture a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/capture.md :: /api/v1/pa/payment_intents/{id}/capture, amount, captured_amount

get_status: supported
  @their_name retrieve a payment intent
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/retrieve :: /api/v1/pa/payment_intents/{id}, status

order is with_order: supported
  @note The confirm call is made on a payment intent that already exists.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: /api/v1/pa/payment_intents/{id}/confirm

order is without_order: unsupported
  @note Confirm takes the id of a payment intent in its path, so there is no payment without one.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: /api/v1/pa/payment_intents/{id}/confirm

capture_method is automatic: supported
  @their_name auto_capture = true, the default
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: auto_capture

capture_method is manual: supported
  @their_name auto_capture = false, then call capture
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: auto_capture

capture_method is manual_multiple: unknown
  @note Capture accepts an amount smaller than the authorized amount. The part of the page that was read does not say whether capture can be called again.

authentication_type is no_three_ds: supported
  @their_name three_ds_action = SKIP_3DS
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: three_ds_action, SKIP_3DS

authentication_type is three_ds: supported
  @their_name three_ds_action = FORCE_3DS
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/confirm.md :: three_ds_action, FORCE_3DS

capture_amount = authorized_amount: supported
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/capture.md :: amount, captured_amount

capture_amount < authorized_amount: supported
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/capture.md :: amount, captured_amount

gives network_code: unknown

# Things Airwallex has that the universe has no node for. They are proposals for
# the universe, not part of it.

outside access_token
  @note Every call needs a bearer token obtained from a login call first.
  @evidence https://www.airwallex.com/docs/api/authentication/api_access_token/login :: /api/v1/authentication/login, x-api-key, x-client-id, token

outside cancel_payment
  @note A payment intent can be cancelled before capture.
  @evidence https://www.airwallex.com/docs/api/payments/payment_intents/cancel.md :: /api/v1/pa/payment_intents/{id}/cancel, cancellation_reason, CANCELLED

outside refund
  @evidence https://www.airwallex.com/docs/api/payments/refunds/retrieve :: /api/v1/pa/refunds/create, payment_intent_id
