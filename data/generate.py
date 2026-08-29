import csv
import random
import uuid
import os
from datetime import datetime, timedelta

def generate_date(is_insufficient_balance=False):
    year = 2024
    month = random.randint(1, 12)
    if is_insufficient_balance:
        # Cluster near month-start (1-3) or month-end (28-28/30)
        if random.random() < 0.5:
            day = random.randint(1, 3)
        else:
            day = random.randint(27, 28) # 28 is safe for all months
    else:
        day = random.randint(1, 28) # 28 is safe for all months
    return datetime(year, month, day).strftime('%Y-%m-%d')

def generate_data(num_records):
    records = []
    
    failure_reasons = [
        'insufficient_balance',
        'bank_technical_decline',
        'network_timeout',
        'card_expired',
        'mandate_expired',
        'card_blocked',
        'customer_cancelled'
    ]
    # Weights reflecting the prompt (most common to rarest)
    failure_weights = [40, 30, 10, 10, 5, 4, 1]
    
    for _ in range(num_records):
        status = 'success' if random.random() < 0.70 else 'failed'
        
        failure_reason = ''
        if status == 'failed':
            failure_reason = random.choices(failure_reasons, weights=failure_weights, k=1)[0]
            
        scheduled_date = generate_date(failure_reason == 'insufficient_balance')
        
        if failure_reason in ['card_expired', 'card_blocked']:
            payment_method = 'saved_card'
            attempt_number = 1
        elif failure_reason == 'mandate_expired':
            payment_method = 'upi_autopay'
            attempt_number = 1
        elif failure_reason == 'customer_cancelled':
            payment_method = random.choice(['upi_autopay', 'saved_card'])
            attempt_number = 1
        elif failure_reason == 'network_timeout':
            payment_method = random.choice(['upi_autopay', 'saved_card'])
            attempt_number = 3
        elif failure_reason == 'bank_technical_decline':
            payment_method = random.choice(['upi_autopay', 'saved_card'])
            attempt_number = 2
        else: # insufficient_balance or success
            payment_method = random.choice(['upi_autopay', 'saved_card'])
            attempt_number = random.randint(1, 3)
            
        record = {
            'transaction_id': f"txn_{uuid.uuid4().hex[:12]}",
            'customer_id': f"cust_{uuid.uuid4().hex[:8]}",
            'subscription_id': f"sub_{uuid.uuid4().hex[:10]}",
            'amount': random.choice([499, 999, 1499, 1999, 2999]),
            'currency': 'INR',
            'payment_method': payment_method,
            'scheduled_date': scheduled_date,
            'attempt_number': attempt_number,
            'status': status,
            'failure_reason': failure_reason
        }
        records.append(record)
        
    return records

def write_csv(filename, data, fieldnames):
    os.makedirs(os.path.dirname(filename), exist_ok=True)
    with open(filename, mode='w', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for row in data:
            writer.writerow({k: row.get(k, '') for k in fieldnames})

def main():
    total_records = 500
    train_size = 400
    
    data = generate_data(total_records)
    random.shuffle(data)
    
    train_data = data[:train_size]
    test_data_raw = data[train_size:]
    
    # Prepare test data (hide failure_reason) and answer key
    test_data = []
    test_answer_key = []
    for record in test_data_raw:
        # Copy record without failure_reason
        test_rec = {k: v for k, v in record.items() if k != 'failure_reason'}
        test_data.append(test_rec)
        
        # Answer key needs transaction_id and failure_reason
        test_answer_key.append({
            'transaction_id': record['transaction_id'],
            'status': record['status'],
            'failure_reason': record['failure_reason']
        })
        
    base_dir = os.path.join(os.path.dirname(__file__), 'generated')
    
    fieldnames = [
        'transaction_id', 'customer_id', 'subscription_id', 'amount', 
        'currency', 'payment_method', 'scheduled_date', 'attempt_number', 
        'status', 'failure_reason'
    ]
    test_fieldnames = [f for f in fieldnames if f != 'failure_reason']
    answer_key_fieldnames = ['transaction_id', 'status', 'failure_reason']
    
    write_csv(os.path.join(base_dir, 'train.csv'), train_data, fieldnames)
    write_csv(os.path.join(base_dir, 'test.csv'), test_data, test_fieldnames)
    write_csv(os.path.join(base_dir, 'test_answer_key.csv'), test_answer_key, answer_key_fieldnames)
    
    print("Successfully generated data:")
    print(f"- {len(train_data)} records in generated/train.csv")
    print(f"- {len(test_data)} records in generated/test.csv")
    print(f"- {len(test_answer_key)} records in generated/test_answer_key.csv")

if __name__ == "__main__":
    main()
