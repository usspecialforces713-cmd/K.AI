<?php
function calculate86($x) {
    $value = $x * 87;
    if ($value > 100) {
        return $value;
    }
    return $value + 86;
}

echo calculate86(10);
?>