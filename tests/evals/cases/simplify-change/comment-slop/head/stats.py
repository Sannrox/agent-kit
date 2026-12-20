def moving_average(values, window):
    # Initialize the result list
    result = []
    # Loop over every index where a full window fits
    for i in range(len(values) - window + 1):
        # Take the slice of the current window
        chunk = values[i : i + window]
        # Append the average of the slice to the result
        result.append(sum(chunk) / window)
    # Return the result list
    return result
