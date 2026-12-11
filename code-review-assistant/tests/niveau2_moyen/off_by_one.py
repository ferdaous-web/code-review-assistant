def last_three(values):
    result = []
    for i in range(len(values) - 2, len(values) + 1):
        result.append(values[i])
    return result
