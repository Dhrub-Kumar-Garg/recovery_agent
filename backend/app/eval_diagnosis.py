import csv
import os
import sys

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app.diagnosis import diagnose_failure

def main():
    test_data_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'test.csv')
    answer_key_path = os.path.join(os.path.dirname(__file__), '..', '..', 'data', 'generated', 'test_answer_key.csv')
    
    # Load answers
    answers = {}
    with open(answer_key_path, mode='r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            answers[row['transaction_id']] = row['failure_reason']
            
    # Load test data and evaluate
    y_true = []
    y_pred = []
    
    with open(test_data_path, mode='r') as f:
        reader = csv.DictReader(f)
        for row in reader:
            if row.get('status') == 'failed':
                tx_id = row['transaction_id']
                true_reason = answers[tx_id]
                pred_reason, conf, evidence = diagnose_failure(row)
                
                y_true.append(true_reason)
                y_pred.append(pred_reason)
                
    # Calculate metrics
    classes = list(set(y_true + y_pred))
    classes.sort()
    
    # Confusion matrix
    cm = {c: {c2: 0 for c2 in classes} for c in classes}
    for t, p in zip(y_true, y_pred):
        cm[t][p] += 1
        
    metrics = {}
    correct = 0
    total = len(y_true)
    
    for c in classes:
        tp = cm[c][c]
        fp = sum(cm[other][c] for other in classes if other != c)
        fn = sum(cm[c][other] for other in classes if other != c)
        
        precision = tp / (tp + fp) if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0
        
        metrics[c] = {
            'precision': precision,
            'recall': recall,
            'f1': f1,
            'support': tp + fn
        }
        correct += tp
        
    accuracy = correct / total if total > 0 else 0
    
    # Write report
    report_path = os.path.join(os.path.dirname(__file__), '..', '..', 'docs', 'diagnosis_eval_report.md')
    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    
    with open(report_path, 'w') as f:
        f.write("# Diagnosis Engine Evaluation Report\n\n")
        f.write(f"**Overall Accuracy:** {accuracy * 100:.2f}%\n\n")
        
        f.write("## Per-Class Metrics\n\n")
        f.write("| Class | Precision | Recall | F1-Score | Support |\n")
        f.write("|---|---|---|---|---|\n")
        for c in classes:
            m = metrics[c]
            f.write(f"| {c} | {m['precision']:.2f} | {m['recall']:.2f} | {m['f1']:.2f} | {m['support']} |\n")
            
        f.write("\n## Confusion Matrix\n\n")
        f.write("| True \\ Pred | " + " | ".join(classes) + " |\n")
        f.write("|---|" + "|".join(["---" for _ in classes]) + "|\n")
        for t in classes:
            row_str = f"| **{t}** | " + " | ".join(str(cm[t][p]) for p in classes) + " |\n"
            f.write(row_str)
            
    print(f"Overall Accuracy: {accuracy * 100:.2f}%")
    if accuracy < 0.75:
        print("WARNING: Accuracy is below 75%. Needs iteration.")
        sys.exit(1)
    else:
        print("SUCCESS: Accuracy is >= 75%.")
        
if __name__ == "__main__":
    main()
