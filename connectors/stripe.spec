# Stripe, filled in a fresh run on 17 December 2026 from pages of its public documentation
# at docs.stripe.com, fetched during the run. A verdict here rests only on what those pages
# said. Where a page did not say, the verdict is unknown.

connector stripe
  @universe 2
  @note Card payments through the Payment Intents API.

# Units
create_order: supported
  @their_name create a PaymentIntent, without confirm
  @note The PaymentIntent is the object a payment is later confirmed on. Created without confirm it stays in requires_payment_method.
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: https://api.stripe.com/v1/payment_intents, amount, currency, requires_payment_method

authorize: supported
  @their_name confirm a PaymentIntent, or create one with confirm=true
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md :: https://api.stripe.com/v1/payment_intents/{{PAYMENT_INTENT_ID}}/confirm, payment_method, payment_method_data, return_url
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: confirm

capture: supported
  @their_name capture a PaymentIntent
  @note Allowed when the status is requires_capture. Uncaptured PaymentIntents are cancelled after a set number of days, 7 by default.
  @evidence https://docs.stripe.com/api/payment_intents/capture.md :: curl -X POST https://api.stripe.com/v1/payment_intents/{{PAYMENT_INTENT_ID}}/capture, requires_capture, amount_to_capture

get_status: supported
  @their_name retrieve a PaymentIntent
  @evidence https://docs.stripe.com/api/payment_intents/retrieve.md :: https://api.stripe.com/v1/payment_intents/{{PAYMENT_INTENT_ID}}, status
  @evidence https://docs.stripe.com/api/payment_intents/object.md :: requires_payment_method, requires_confirmation, requires_action, processing, requires_capture, canceled, succeeded

create_access_token: unknown
  @note Calls are authenticated with a static API key. The Workload Identity Federation page describes exchanging a cloud identity token for a Stripe access token that expires after 1 hour, but it is in private preview, is done inside the SDK, and the page gives no method or path for the exchange call.

# Options
capture_method is automatic: supported
  @their_name capture_method = automatic, or automatic_async which is the default
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: capture_method, automatic, automatic_async

capture_method is manual: supported
  @their_name capture_method = manual
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: capture_method, manual
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md :: requires_capture

capture_method is manual_multiple: supported
  @their_name capture_method = manual with payment_method_options[card][request_multicapture] = if_available, then capture with final_capture = false
  @note Conditional. Offered to accounts on IC+ pricing, online card payments only, on a listed set of card networks. Whether one payment can use it is reported after authorize in payment_method_details.card.multicapture.status of the latest charge, as available or unavailable. Up to 50 non-final captures, then one final capture.
  @evidence https://docs.stripe.com/payments/multicapture.md?platform=web&ui=elements :: payment_method_options[card][request_multicapture]=if_available, final_capture=false, payment_method_details.card.multicapture.status, IC+ pricing
  @evidence https://docs.stripe.com/api/payment_intents/capture.md :: final_capture

authentication_type is three_ds: supported
  @their_name payment_method_options.card.request_three_d_secure = any or challenge
  @note any asks for 3DS with a preference for a frictionless flow, challenge for a challenge flow. The issuer decides the final flow. When authentication is needed the PaymentIntent goes to requires_action with next_action.
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md?query=payment_method_options :: request_three_d_secure, any, challenge
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md :: requires_action, next_action

authentication_type is no_three_ds: unknown
  @note request_three_d_secure lists automatic, any and challenge. No listed value asks for a payment without 3DS. automatic, the default, leaves the decision to Stripe. error_on_requires_action = true fails the attempt when authentication would be required, it does not skip it. The pages read do not say whether a caller can force no 3DS.

order is with_order: supported
  @note A PaymentIntent is created first and confirm is called on its id.
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md :: https://api.stripe.com/v1/payment_intents/{{PAYMENT_INTENT_ID}}/confirm, id

order is without_order: supported
  @their_name confirm = true on create
  @note One call creates and confirms, so no object has to exist before the payment starts.
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: confirm, https://api.stripe.com/v1/payment_intents

access is with_token: unknown
  @note See create_access_token. A short-lived access token exists under Workload Identity Federation, in private preview, and the page does not show the call that issues it or how the token is carried.

access is without_token: supported
  @their_name API key as the HTTP Basic Auth username, or Authorization: Bearer with the key
  @note The key is static and is not obtained from a login call.
  @evidence https://docs.stripe.com/api/authentication.md :: HTTP Basic Auth, Authorization: Bearer, sk_test_, sk_live_, rk_live_

# Conditions
capture_amount = authorized_amount: supported
  @note amount_to_capture is optional and defaults to the full amount_capturable.
  @evidence https://docs.stripe.com/api/payment_intents/capture.md :: amount_to_capture, amount_capturable

capture_amount < authorized_amount: supported
  @note amount_to_capture must be less than or equal to the original amount. Without multicapture the capture is final, the rest is released and the status becomes succeeded, so the universe state partially_captured only matches when final_capture is false.
  @evidence https://docs.stripe.com/api/payment_intents/capture.md :: amount_to_capture, final_capture
  @evidence https://docs.stripe.com/api/charges/object.md :: amount_captured

# Values the processor returns
gives order_id: supported
  @their_name id of the PaymentIntent
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: id

gives network_code: unknown
  @note The universe does not say which code this is. Candidates, all on the Charge that latest_charge points to and not on the PaymentIntent itself: payment_method_details.card.authorization_code, payment_method_details.card.network_transaction_id, outcome.network_decline_code, outcome.network_advice_code.

gives authorized_amount: supported
  @their_name amount_capturable on the PaymentIntent. payment_method_details.card.amount_authorized on the latest charge
  @note The charge field is only in the response when latest_charge is expanded.
  @evidence https://docs.stripe.com/api/payment_intents/object.md :: amount_capturable
  @evidence https://docs.stripe.com/api/charges/object.md?query=payment_method_details :: payment_method_details.card.amount_authorized

gives connector_transaction_id: supported
  @their_name id of the PaymentIntent. latest_charge is the id of the charge behind it
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md :: id, latest_charge

gives access_token: unknown
  @note See create_access_token.

gives net_charged_amount: supported
  @their_name amount_received on the PaymentIntent. amount_captured on the latest charge
  @evidence https://docs.stripe.com/api/payment_intents/capture.md :: amount_received
  @evidence https://docs.stripe.com/api/charges/object.md :: amount_captured

# Things Stripe has that the universe has no node for.

outside async_capture
  @note A third capture method and the default. The capture finishes in the background, so balance_transaction on the charge can be null right after confirmation and arrives with the charge.updated event.
  @evidence https://docs.stripe.com/payments/payment-intents/asynchronous-capture.md :: automatic_async, balance_transaction, charge.updated

outside three_ds_left_to_processor
  @note The default for 3DS is neither of the universe's two options: Stripe decides per payment whether to authenticate.
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md?query=payment_method_options :: request_three_d_secure, automatic

outside three_ds_flow_preference
  @note When 3DS is requested the caller also states a preference for a frictionless or a challenge flow.
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md?query=payment_method_options :: any, challenge

outside external_three_ds
  @note 3DS done with a third-party provider, with the result passed in on confirm.
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md?query=payment_method_options :: three_d_secure, cryptogram, transaction_id, version, electronic_commerce_indicator

outside three_ds_exemption
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md?query=payment_method_options :: exemption_indicator, low_risk, none

outside next_action
  @note What the customer must do next. For cards a redirect or a hand-off to the client SDK. Other payment methods have their own types.
  @evidence https://docs.stripe.com/api/payment_intents/object.md?query=next_action :: next_action.type, next_action.redirect_to_url.url, next_action.use_stripe_sdk

outside fail_instead_of_authenticate
  @note The caller can ask for the attempt to fail when it would need a customer action, or say the customer is not present.
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: error_on_requires_action, off_session

outside confirmation_method
  @note With manual, the PaymentIntent returns to requires_confirmation after the customer action and the server must confirm again. A state the universe has no node for.
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: confirmation_method, requires_confirmation

outside failure_returns_to_start
  @note A failed attempt is not an end state. The PaymentIntent goes back to requires_payment_method so the payment can be retried, and to canceled once the confirmation limit is reached.
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md :: requires_payment_method, canceled

outside cancelled
  @note A PaymentIntent status the universe has no state for, with a reason.
  @evidence https://docs.stripe.com/api/payment_intents/object.md :: canceled, cancellation_reason, canceled_at

outside review_hold
  @note A payment can be placed in review.
  @evidence https://docs.stripe.com/api/payment_intents/object.md :: review
  @evidence https://docs.stripe.com/api/charges/object.md?query=outcome :: manual_review, elevated_risk_level

outside final_capture
  @note Each capture says whether it is the last one. A final capture releases what is left of the hold. Capturing 0 with final_capture true releases the rest after at least one capture.
  @evidence https://docs.stripe.com/payments/multicapture.md?platform=web&ui=elements :: final_capture, amount_to_capture=0

outside capability_reported_after_authorize
  @note Whether multicapture, overcapture, incremental or extended authorization can be used is asked for with if_available and answered per payment on the charge, after authorize.
  @evidence https://docs.stripe.com/api/payment_intents/confirm.md?query=payment_method_options :: request_multicapture, request_overcapture, request_incremental_authorization, request_extended_authorization, if_available, never
  @evidence https://docs.stripe.com/api/charges/object.md?query=payment_method_details :: payment_method_details.card.multicapture.status, payment_method_details.card.overcapture.status, payment_method_details.card.incremental_authorization.status, payment_method_details.card.extended_authorization.status

outside overcapture
  @note Capturing more than the authorized amount, up to a maximum the charge reports.
  @evidence https://docs.stripe.com/api/charges/object.md?query=payment_method_details :: payment_method_details.card.overcapture.maximum_amount_capturable

outside authorization_expiry
  @note The time after which an uncaptured hold is released.
  @evidence https://docs.stripe.com/api/charges/object.md?query=payment_method_details :: payment_method_details.card.capture_before

outside idempotency_key
  @note Optional. All POST requests accept it. Keys are up to 255 characters and are removed after at least 24 hours.
  @evidence https://docs.stripe.com/api/idempotent_requests.md :: Idempotency-Key

outside merchant_order_reference
  @note The business's own reference for the transaction, sent on to card networks. Not an order registered with the processor.
  @evidence https://docs.stripe.com/api/payment_intents/create.md?query=payment_details :: payment_details.order_reference, payment_details.customer_reference

outside api_version
  @note The request examples pin an API version in a header.
  @evidence https://docs.stripe.com/api/payment_intents/create.md :: Stripe-Version
