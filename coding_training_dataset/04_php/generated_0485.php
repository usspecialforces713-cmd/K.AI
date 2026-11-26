<?php
function calculate85($x) {
    $value = $x * 86;
    if ($value > 100) {
        return $value;
    }
    return $value + 85;
}

echo calculate85(10);
?>