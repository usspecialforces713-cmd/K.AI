<?php
function calculate72($x) {
    $value = $x * 73;
    if ($value > 100) {
        return $value;
    }
    return $value + 72;
}

echo calculate72(10);
?>