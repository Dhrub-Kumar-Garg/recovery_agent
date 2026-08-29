import csv
import os
import sys

# Add parent directory to path so we can import app
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.diagnosis import diagnose_failure

def main():
    data_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'train.csv')
    
    if not os.path.exists(data_path):
        print(f"Error: Could not find train.csv at {data_path}")
        sys.exit(1)
        
    failed_records_evaluated = 0
    match_count = 0
    
    with open(data_path, mode='r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('status') == 'failed':
                true_reason = row.get('failure_reason')
                pred_reason, conf, evidence = diagnose_failure(row)
                
                failed_records_evaluated += 1
                if true_reason == pred_reason:
                    match_count += 1
                    
                # Assertions requested in definition of done
                assert pred_reason is not None and pred_reason != "unknown", f"No reason predicted for row: {row}"
                assert evidence is not None and len(evidence) > 0, f"No evidence provided for row: {row}"

    print(f"Evaluation Complete!")
    print(f"Total failed records evaluated: {failed_records_evaluated}")
    if failed_records_evaluated > 0:
        accuracy = (match_count / failed_records_evaluated) * 100
        print(f"Predicted Reason matches True Label (Rule accuracy on synthetic data): {accuracy:.2f}%")
        
    print("All failed rows successfully received a predicted reason and non-null evidence.")

if __name__ == "__main__":
    main()
